"""机械传动初选。三种输出共享计算数据，Office 依赖仅在导出时加载。"""
import math
import re
from pathlib import Path
from types import SimpleNamespace


_FIELDS = {
    'rpm': '电机额定转速 (r/min)', 'power': '电机额定功率 (kW)',
    'ratio': '总传动比', 'eff': '总效率', 'target': '目标输出转速 (r/min)',
    'torque': '工作端需求扭矩 (N·m)', 'service': '工况系数',
    'rated': '减速器额定输出扭矩 (N·m)', 'z1': '主动轮齿数', 'z2': '从动轮齿数',
    'module': '模数 (mm)', 'width': '齿宽 (mm)', 'stops': '工位数',
    'stroke': '行程 (mm)', 'level': '设计等级',
}
_KINDS = {'feeder': '分度送料机构', 'gear': '齿轮传动机构',
          'slider': '曲柄滑块机构', 'belt': '带传动机构'}
_INK, _TEAL, _RUST, _GREY = '152E37', '006D66', 'AB4527', '455F67'
_LIGHT, _WHITE, _MINT = 'EFF5F3', 'FFFFFF', '80E2CE'
_FONT = 'Microsoft YaHei'


def _clean(value):
    return re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]', '', str(value or '')).strip()


def _short(value, n):
    text = ' '.join(_clean(value).split())
    return text if len(text) <= n else text[:n - 1].rstrip() + '…'


def _number(p, key):
    label = f'{_FIELDS[key]} [{key}]'
    try:
        if isinstance(p[key], bool):
            raise ValueError
        x = float(p[key])
    except (KeyError, ValueError, TypeError, OverflowError):
        raise ValueError(f'{label} 请输入有效数字') from None
    if not math.isfinite(x) or x <= 0:
        raise ValueError(f'{label} 必须是大于 0 的有限数')
    if key == 'eff' and x > 1:
        raise ValueError(f'{label} 应满足 0 < η ≤ 1，例如 90% 填 0.9')
    if key in ('ratio', 'service') and x < 1:
        raise ValueError(f'{label} 不得小于 1')
    if key in ('z1', 'z2', 'stops', 'level'):
        if not x.is_integer() or (key != 'level' and x < 2):
            raise ValueError(f'{label} 应为' + ('1 至 5 的整数' if key == 'level' else '不小于 2 的整数'))
        if key == 'level' and x > 5:
            raise ValueError(f'{label} 应为 1 至 5 的整数')
        return int(x)
    return x


def _fmt(x):
    if x and (abs(x) < .001 or abs(x) >= 1e6):
        return f'{x:.5g}'
    return f'{x:.5f}'.rstrip('0').rstrip('.')


def _study(p):
    kind = p.get('kind', 'gear')
    if kind not in _KINDS:
        raise ValueError('机构类型 [kind] 仅支持 feeder、gear、slider、belt')
    keys = [key for key in _FIELDS if key not in ('stops', 'stroke', 'level')]
    if kind == 'feeder':
        keys.append('stops')
    if kind == 'slider' or (kind == 'feeder' and 'stroke' in p):
        keys.append('stroke')
    if 'level' in p:
        keys.append('level')
    a = SimpleNamespace(**{key: _number(p, key) for key in keys})
    a.kind = _KINDS[kind]
    a.title = _clean(p.get('title')) or a.kind
    a.idea = _clean(p.get('idea'))
    changes = p.get('improvements') or []
    if isinstance(changes, str):
        changes = changes.splitlines()
    a.changes = [_clean(v) for v in changes if _clean(v)]
    try:
        a.pair = a.z2 / a.z1
        a.rest = a.ratio / a.pair
        a.n = a.rpm / a.ratio
        a.it = a.rpm / a.target
        a.err = (a.n - a.target) / a.target * 100
        a.d1, a.d2 = a.module * a.z1, a.module * a.z2
        a.center = (a.d1 + a.d2) / 2
        a.td = a.torque * a.service
        a.pw = a.torque * a.target / 9550
        a.pt = a.pw * a.service / a.eff
        a.pa = a.td * a.n / (9550 * a.eff)
        a.tm = 9550 * a.power / a.rpm
        a.out = a.tm * a.ratio * a.eff
        a.limit = min(a.out, a.rated)
        a.margin = (a.limit / a.td - 1) * 100
        a.n1 = a.rpm / a.pair
        a.corrected = a.target * a.ratio
        if not all(math.isfinite(v) for v in vars(a).values() if isinstance(v, (int, float))):
            raise OverflowError
        if min(a.n, a.pair, a.rest, a.tm, a.td, a.pt, a.out, a.d1, a.d2) <= 0:
            raise OverflowError
    except (OverflowError, ZeroDivisionError):
        raise ValueError('传动计算超出数值范围，请检查功率、转速、效率、速比和尺寸的单位与数量级') from None

    f = _fmt
    a.speed_ok = math.isclose(a.n, a.target, rel_tol=1e-10)
    a.speed = '与目标一致' if a.speed_ok else f'偏差 {a.err:+.3g}%，待确认允许偏差'
    a.actions = []
    if not a.speed_ok:
        a.actions.append(f'若保持电机转速，将总比调至 {f(a.it)}；若保持总比，电机需运行在 {f(a.corrected)} r/min，须核对调速范围和降额。')
    if a.power < a.pt:
        a.actions.append(f'目标转速下电机功率不足，按相同效率至少需 {f(a.pt)} kW。')
    if a.out < a.td:
        a.actions.append(f'当前总比下电机折算扭矩不足，保持转速和效率时额定功率至少需 {f(a.pa)} kW。')
    if a.rated < a.td:
        a.actions.append(f'减速器额定输出扭矩不足，需选不低于 {f(a.td)} N·m 的规格。')
    if a.out > a.rated:
        a.actions.append('电机满载折算扭矩超过减速器额定值，需核定限矩保护或提高减速器容量。')
    if a.rest < 1 - 1e-10:
        a.actions.append('其余级需增速；若只允许减速，应重配齿数或总比。')
    if min(a.z1, a.z2) < 17:
        a.actions.append('齿数较少，按标准 20° 全齿高齿形存在根切风险，需校核变位和干涉。')
    if a.power < a.pt or a.limit < a.td:
        a.result = '容量不足，需调整选型'
    elif a.actions:
        a.result = '容量满足，仍有待核事项'
    else:
        a.result = '转速匹配，稳态容量满足'

    if kind == 'feeder':
        a.motion = f'{a.stops} 工位均布，每步转角 360° / {a.stops} = {f(360/a.stops)}°。'
        if hasattr(a, 'stroke'):
            a.motion += f'推料行程为 {f(a.stroke)} mm。'
        a.test = '叠加分度和推料位移曲线，确认推杆进入与退出均在停歇段内，记录最小避让间隙。'
    elif kind == 'slider':
        a.motion = f'对心曲柄滑块行程 S = {f(a.stroke)} mm，曲柄半径 S / 2 = {f(a.stroke/2)} mm。'
        a.test = '按连杆长度复核最大压力角和死点，测量换向冲击、导轨侧向载荷与端部间隙。'
    elif kind == 'belt':
        a.motion = '总比须包含带传动的实际速比。普通带需计入滑差，同步带按带轮齿数计算。'
        a.test = '核对带轮节径、中心距、小轮包角与张紧行程；负载试验时测量输入、输出转速。'
    else:
        a.motion = f'外啮合齿轮副反向旋转，分度圆直径为 {f(a.d1)} 和 {f(a.d2)} mm。'
        a.test = '核对轴间距、齿侧间隙与接触斑点；取得材料、热处理和载荷谱后校核齿面接触与齿根弯曲疲劳。'
    a.boundary = '工作端与减速器输出轴按同轴直联处理。η 为全链效率，工况系数 K 只计一次。若输出端另有传动，须先将负载折算至减速器输出轴。'
    a.pending = '本次为稳态初选。定型前还需核对起动峰值、折算惯量、工作制、热容量、轴承寿命与厂家样本。'
    a.sections = [
        ('总传动比与输出转速', [
            f'目标总比 i需 = {f(a.rpm)} / {f(a.target)} = {f(a.it)}。',
            f'按所选总比 i总 = {f(a.ratio)}，n出 = {f(a.rpm)} / {f(a.ratio)} = {f(a.n)} r/min，{a.speed}。',
            f'一级齿轮副 i齿 = z₂ / z₁ = {a.z2} / {a.z1} = {f(a.pair)}；其余各级速比之积 = i总 / i齿 = {f(a.rest)}。',
            f'若该副由电机直驱，一级输出为 {f(a.n1)} r/min。总比已含该副，不再重复相乘。',
        ]),
        ('目标工况与电机功率', [
            f'工作功率 P工 = T工 × n目标 / 9550 = {f(a.torque)} × {f(a.target)} / 9550 = {f(a.pw)} kW。',
            f'设计扭矩 T设 = K × T工 = {f(a.service)} × {f(a.torque)} = {f(a.td)} N·m。',
            f'目标所需轴功率 P需 = K × P工 / η = {f(a.service)} × {f(a.pw)} / {f(a.eff)} ≈ {f(a.pt)} kW。',
            f'电机额定 {f(a.power)} kW，目标功率校核：{"满足" if a.power >= a.pt else "不足"}。当前输出转速下需 {f(a.pa)} kW。',
        ]),
        ('当前总比下的输出扭矩', [
            f'电机额定扭矩 T电 = 9550 × {f(a.power)} / {f(a.rpm)} ≈ {f(a.tm)} N·m。',
            f'电机折算值 T折 = T电 × i总 × η ≈ {f(a.tm)} × {f(a.ratio)} × {f(a.eff)} ≈ {f(a.out)} N·m。',
            f'减速器额定输出 {f(a.rated)} N·m，对设计扭矩 {f(a.td)} N·m：{"满足" if a.rated >= a.td else "不足"}。',
            f'可用上限 min(T折, T额) = {f(a.limit)} N·m，裕量 (上限 / T设 − 1) × 100% = {a.margin:+.2f}%。',
        ]),
        ('一级直齿轮几何与机构检查', [
            f'标准无变位外啮合假设：m = {f(a.module)} mm，齿宽 b = {f(a.width)} mm，d = mz。',
            f'd₁ = {f(a.d1)} mm，d₂ = {f(a.d2)} mm，中心距 a = (d₁ + d₂) / 2 = {f(a.center)} mm。',
            a.motion, a.test,
        ]),
    ]
    return a


def calculate(p) -> str:
    a = _study(p)
    lines = [f'电机与减速器初选｜{a.result}', a.boundary]
    for index, (name, rows) in enumerate(a.sections, 1):
        lines.extend(['', f'{index:02d}  {name}', *rows])
    lines.extend(['', '05  选型建议与边界', *a.actions, a.pending])
    return '\n'.join(lines)


def _save(document, folder, name):
    path = Path(folder) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    document.save(str(path))
    return path


def report(p, folder, answer, sources):
    """导出可修改的 A4 说明书。保留完整模型答复和资料原文，独立于计算结果。"""
    from docx import Document
    from docx.shared import Mm, Pt, RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    a, f = _study(p), _fmt
    doc = Document()
    doc.core_properties.title = a.title[:240]
    doc.core_properties.author = 'MechStudio'
    page = doc.sections[0]
    page.page_width, page.page_height = Mm(210), Mm(297)
    page.left_margin, page.right_margin = Mm(23), Mm(21)
    page.top_margin, page.bottom_margin = Mm(22), Mm(21)
    normal = doc.styles['Normal']
    normal.paragraph_format.line_spacing = 1.38
    normal.paragraph_format.space_after = Pt(6)

    def run(par, text, size=11, color=_INK, bold=False):
        r = par.add_run(text)
        r.font.name, r.font.size, r.bold = 'Calibri', Pt(size), bold
        r._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), _FONT)
        r.font.color.rgb = RGBColor.from_string(color)
        return r

    def body(text, **style):
        for line in text.splitlines():
            if line.strip():
                run(doc.add_paragraph(), line.strip(), **style)

    def heading(text, new=False, level=1):
        par = doc.add_heading(level=level)
        par.paragraph_format.page_break_before = new
        par.paragraph_format.space_before = Pt(0 if new else 11)
        par.paragraph_format.space_after = Pt(7)
        run(par, text, 17 if level == 1 else 13, _TEAL, True)

    def table(rows):
        t = doc.add_table(rows=0, cols=2)
        t.autofit = False
        widths = (Mm(39), Mm(127))
        for col, width in zip(t.columns, widths):
            col.width = width
        for i, row in enumerate(rows):
            tr = t.add_row()
            if not i:
                tr._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
            for j, (cell, value) in enumerate(zip(tr.cells, row)):
                cell.width = widths[j]
                fill = OxmlElement('w:shd')
                fill.set(qn('w:fill'), _INK if not i else (_LIGHT if i % 2 else 'F9FBFA'))
                cell._tc.get_or_add_tcPr().append(fill)
                par = cell.paragraphs[0]
                par.paragraph_format.space_before = par.paragraph_format.space_after = Pt(4)
                run(par, value, 10.5, _WHITE if not i else _INK, not i or not j)

    run(page.header.paragraphs[0], '机械设计说明书     /     ' + a.kind, 9, _TEAL, True)
    foot = page.footer.paragraphs[0]
    foot.alignment = 2
    run(foot, '传动方案初选     /     ', 9, _GREY)
    field = OxmlElement('w:fldSimple')
    field.set(qn('w:instr'), 'PAGE')
    foot._p.append(field)
    run(doc.add_paragraph(), a.title, 24, _INK, True)
    body(a.result, size=14, color=_RUST if a.actions else _TEAL, bold=True)
    heading('01   设计任务与参数')
    body(a.idea or a.motion)
    table([
        ('位置', '给定值与设计条件'),
        ('驱动端', f'{f(a.power)} kW，额定转速 {f(a.rpm)} r/min'),
        ('工作端', f'目标 {f(a.target)} r/min，需求扭矩 {f(a.torque)} N·m'),
        ('传动链', f'总比 {f(a.ratio)}，总效率 {f(a.eff)}，工况系数 {f(a.service)}'),
        ('减速器', f'额定输出扭矩 {f(a.rated)} N·m'),
        ('一级齿轮副', f'{a.z1} 齿驱动 {a.z2} 齿，模数 {f(a.module)} mm，齿宽 {f(a.width)} mm'),
    ])
    heading('选型依据', level=2)
    body(a.boundary)
    body(f'按当前总比计算，输出转速为 {f(a.n)} r/min，{a.speed}。设计扭矩为 {f(a.td)} N·m，可用扭矩上限为 {f(a.limit)} N·m。')
    for item in a.actions:
        body(item, color=_RUST)
    body(a.pending, color=_GREY)

    heading('02   传动计算与容量校核', True)
    body('功率单位为 kW，转速单位为 r/min，扭矩单位为 N·m。由 P = Tω 换算得系数 60 000 / (2π) ≈ 9550。以下数值仅在显示时取舍。', color=_GREY, size=10)
    for i, (label, rows) in enumerate(a.sections[:3], 1):
        heading(f'2.{i}   {label}', level=2)
        for row in rows:
            body(row)
    heading('03   机构设计与验证计划', True)
    for text in a.sections[3][1][:-1]:
        body(text)
    heading('方案改进', level=2)
    if a.changes:
        table([('序号', '问题与拟采取的措施')] + [(f'{i:02d}', v) for i, v in enumerate(a.changes, 1)])
    else:
        body('尚未记录改进项。试验时分别保存调整前后的载荷、转速与位移记录。')
    heading('验证顺序与判据', level=2)
    table([('步骤', '应取得的证据'), ('机构复核', a.test),
           ('低速空载', '确认旋向、润滑与防护，检查一个完整周期内有无运动干涉。'),
           ('分级加载', f'测量输出转速，与 {f(a.target)} r/min 比较；按任务书允许偏差判定。记录稳态和起动峰值扭矩。'),
           ('连续运行', '记录温升、振动与噪声，与厂家规定的工作制和限值逐项比较。')])
    if _clean(answer) or _clean(sources):
        heading('附录   方案讨论与资料摘录', True)
        body('下列内容不参与前述数值计算。引用前请核对原件、版本和适用工况。', color=_GREY)
        for label, text in [('模型答复（待复核）', answer), ('项目资料摘录', sources)]:
            if _clean(text):
                heading(label, level=2)
                body(_clean(text), size=10.5)
    return _save(doc, folder, '设计说明书.docx')


def slides(p, folder, answer, sources):
    """宽屏演示文稿：文字、传动图、比较条均为 PowerPoint 原生对象。"""
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE
    from pptx.oxml.xmlchemy import OxmlElement

    a, f = _study(p), _fmt
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13 + 1/3), Inches(7.5)
    deck.core_properties.title = a.title[:240]
    deck.core_properties.author = 'MechStudio'
    rgb = RGBColor.from_string

    def box(x, y, w, h, value, size=18, color=_INK, bold=False):
        frame = s.shapes.add_textbox(*map(Inches, (x, y, w, h))).text_frame
        frame.margin_top = frame.margin_left = frame.margin_bottom = frame.margin_right = 0
        frame.word_wrap = True
        frame.auto_size = MSO_AUTO_SIZE.NONE
        frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        par = frame.paragraphs[0]
        par.line_spacing = 1.1
        r = par.add_run()
        r.text = value
        r.font.name, r.font.size, r.font.bold = _FONT, Pt(size), bold
        r.font.color.rgb = rgb(color)
        ea = OxmlElement('a:ea')
        ea.set('typeface', _FONT)
        r._r.get_or_add_rPr().append(ea)

    def shape(x, y, w, h, color, form=MSO_SHAPE.RECTANGLE):
        obj = s.shapes.add_shape(form, *map(Inches, (x, y, w, h)))
        obj.fill.solid()
        obj.fill.fore_color.rgb = rgb(color)
        obj.line.fill.background()
        obj.shadow.inherit = False

    def page(title, notes, dark=False):
        nonlocal s
        s = deck.slides.add_slide(deck.slide_layouts[6])
        bg = s.background.fill
        bg.solid()
        bg.fore_color.rgb = rgb(_INK if dark else 'FAFCFB')
        s.notes_slide.notes_text_frame.text = _clean(notes)
        tint = _MINT if dark else _TEAL
        box(.72, .41, 10, .35, '机械设计答辩     /     ' + a.kind, 13, tint, True)
        box(12.1, .41, .65, .35, f'{len(deck.slides):02d}', 14, tint, True)
        if title:
            box(.72, .99, 12, .72, title, 32, _WHITE if dark else _INK, True)

    s = None
    page('', a.title + '\n' + a.idea, True)
    box(.72, 1.36, 11.9, 2.05, _short(a.title, 36), 39, _WHITE, True)
    box(.72, 3.6, 11.7, .95, _short(a.idea or a.motion, 72), 18, _MINT)
    for i, (label, value) in enumerate([('额定功率', f'{f(a.power)} kW'), ('目标转速', f'{f(a.target)} r/min'), ('工作扭矩', f'{f(a.torque)} N·m')]):
        x = .72 + i * 4.1
        box(x, 5.3, 3.9, .38, label, 15, _MINT)
        box(x, 5.85, 3.9, .75, value, 26 if len(value) < 13 else 19, _WHITE, True)

    page('总传动比如何分配？', '\n'.join(a.sections[0][1]))
    for i, (title, value) in enumerate([('电机转速', f(a.rpm)), ('一级齿轮比', f(a.pair)), ('其余级合成比', f(a.rest)), ('输出转速', f(a.n))]):
        x = .72 + 3.12*i
        box(x, 2.32, 2.55, .41, title, 16, _GREY)
        box(x, 2.99, 2.55, .75, value, 31 if len(value) < 9 else 21, _TEAL, True)
        if i < 3:
            shape(x+2.48, 3.17, .43, .31, _RUST, MSO_SHAPE.RIGHT_ARROW)
    box(.72, 4.18, 12, .65, f'总比 {f(a.ratio)} 已含 {a.z2} / {a.z1} 这一对齿轮，不再重复相乘。', 21, _INK, True)
    box(.72, 5.15, 11.9, 1.18, f'转速单位：r/min。目标总比为 {f(a.it)}，当前输出转速{a.speed}。', 18, _GREY)

    page('目标转速下，电机需要多大功率？', '\n'.join(a.sections[1][1]))
    box(.72, 2.32, 5, .48, '所需电机轴功率', 18, _GREY)
    box(.72, 2.99, 5.35, 1.1, f'{f(a.pt)} kW', 42 if len(f(a.pt)) < 9 else 29, _TEAL, True)
    ok = a.power >= a.pt
    box(.72, 4.36, 5.3, .9, f'额定 {f(a.power)} kW，' + ('满足需求' if ok else '功率不足'), 20, _TEAL if ok else _RUST, True)
    for i, text in enumerate(a.sections[1][1][:3]):
        box(6, 2.03 + i*1.34, 6.55, 1.26, text, 16)
    box(.72, 6.19, 11.95, .68, f'总效率 η = {f(a.eff)}，工况系数 K = {f(a.service)}。按当前总比与额定转速运行时需 {f(a.pa)} kW。', 15, _GREY)

    page('输出扭矩受哪一项限制？', a.boundary + '\n' + '\n'.join(a.sections[2][1]))
    cap = max(a.td, a.out, a.rated)
    for i, (label, val) in enumerate([('设计需求', a.td), ('电机折算', a.out), ('减速器额定', a.rated)]):
        y = 2.28 + i*1.02
        box(.72, y, 2.3, .51, label, 18, _INK, True)
        shape(3.21, y+.08, max(.01, 6.1*val/cap), .35, _INK if not i else (_TEAL if val >= a.td else _RUST))
        box(9.77, y, 2.94, .51, f'{f(val)} N·m', 17, _INK, True)
    box(.72, 5.34, 12, .77, f'取两项供给中的较小值：{f(a.limit)} N·m，裕量 {a.margin:+.2f}%。', 21, _TEAL if a.margin >= 0 else _RUST, True)
    box(.72, 6.24, 11.92, .58, '工作端与减速器输出轴按同轴直联计算。若另有传动，应先折算负载。', 15, _GREY)

    page('机构尺寸与动作验证', '\n'.join(a.sections[-1][1]) + '\n' + '\n'.join(a.changes))
    box(.72, 2.12, 5, .5, '一级齿轮中心距', 17, _GREY)
    box(.72, 2.76, 5.05, .91, f'{f(a.center)} mm', 35, _TEAL, True)
    box(.72, 3.91, 4.95, 1.04, f'模数 {f(a.module)} mm，齿宽 {f(a.width)} mm。分度圆直径 {f(a.d1)} / {f(a.d2)} mm。', 16)
    for i, (label, text) in enumerate([('动作', a.motion), ('验证', a.test), ('改进', a.changes[0] if a.changes else '根据试验结果调整结构，记录调整前后的数据。')]):
        y = 2.04 + 1.55*i
        box(6.03, y, 1.15, 1.32, label, 17, _TEAL, True)
        box(7.31, y, 5.26, 1.32, _short(text, 53), 15)
    if _clean(answer) or _clean(sources) or len(a.changes) > 1:
        page('方案改进与资料依据', '\n'.join([*a.changes, _clean(answer), _clean(sources)]))
        for i, (label, text) in enumerate([('改进记录', '；'.join(a.changes) or '尚未记录改进措施。'), ('模型建议', answer or '暂无模型答复。'), ('资料摘录', sources or '暂未导入项目资料。')]):
            y = 2 + i*1.51
            box(.72, y, 2.14, 1.26, label, 18, _TEAL, True)
            box(3.1, y, 9.46, 1.26, _short(text, 76), 16)
        box(.72, 6.65, 11.7, .37, '全文见本页备注。模型建议和资料摘录需与原件及实际工况核对。', 13, _GREY)

    page(a.result, calculate(p), True)
    items = a.actions + [a.test, a.pending, '以实测输出转速和扭矩复核计算值，再确定电机及减速器型号。']
    for i, item in enumerate(items[:3]):
        y = 2.06 + 1.55*i
        box(.72, y, 1.08, 1.22, f'{i+1:02d}', 25, _MINT, True)
        box(2.02, y, 10.58, 1.22, _short(item, 68), 18, _WHITE)
    return _save(deck, folder, '方案答辩.pptx')
