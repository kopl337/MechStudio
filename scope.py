"""工程范围：用户决定课题与深度；模板只提出工作和验收要求。"""
import re
from pathlib import Path


LEVELS = [
    dict(name='基本完成', plans=1, desc='围绕任务书的必做项，完成一条最短可行的功能链。', checks=[
        '逐项对应任务指标、单位、来源和交付位置', '用一个完整工作循环说明输入、执行动作和输出']),
    dict(name='简易实用', plans=2, desc='比较两条实现路径，优先标准件、少零件和易装拆。', checks=[
        '核实两种方案都满足硬约束，再比较成本与装拆', '列出自制件、标准件和选用依据']),
    dict(name='较复杂', plans=3, desc='比较三种构型，细化模块接口、动作配合与极限位置。', checks=[
        '给出模块接口、载荷传递及关键尺寸关系', '复核动作先后、极位间隙与潜在干涉']),
    dict(name='实际生产导向', plans=3, desc='在方案比选上增加工艺、可靠性、安全与验证计划。', checks=[
        '列出材料、工艺、公差与装配检验依据', '逐项记录失效后果、防护措施和试验判据']),
    dict(name='专利创新导向', plans=4, desc='在工程论证上增加现有技术对照、差异特征和替代实现。', checks=[
        '对照可追溯的公开资料，逐项标出共同点和差异', '将结构差异与可测效果配对，说明替代方案及待验证点']),
]

# 每个步骤对应两项可执行工作和一项验收要求。未指定机构时不推定动力类型。
_STEPS = {
    'design': ('从任务书抄录工作对象、输入和输出，标出不可变条件', '按选定深度提出构型，说明工作循环和选用理由', '每个硬指标都能对应到结构、计算或待补证据'),
    'route': ('标明动力源、运动转换、执行端及分支', '逐段注明方向、运动副、运动参数和相位约束', '逐条追踪输入到输出，检查自由度和循环闭合'),
    'analysis': ('明确输入运动、工作循环、工况和单位', '计算速度、加速度、行程或节拍以及名义载荷/反力，标出假设', '区分解析初算、CAE 求解和待验证项，给出可回填的仿真证据'),
    'report': ('按工况列出已知量、待求量、单位和数据出处', '确定选型方法，给出适用条件、公式、代入和余量', '对照允许值复算，标出缺少样本或试验的结论'),
    'cad': ('确定骨架、设计基准、驱动尺寸及零部件依赖', '按功能模块规划建模、装配和修改顺序', '实机重建后检查自由度、干涉及关键尺寸回读'),
    'drawing': ('确认出图对象、版本、比例和投影视图', '逐项分配尺寸链、基准、公差和技术要求', '核对三维来源、图面可读性及实际导出格式'),
    'film': ('按装配、工作、问题与改进、环绕、分解和复原拆镜头', '逐镜记录部件、机位、时长、触发动作和结束姿态', '逐段回放并区分运动示意、预测风险和实测问题'),
    'slides': ('按任务目标、设计取舍、计算依据和结果梳理讲解顺序', '为每页指定核心结论、图表来源和答辩问题', '用原始计算或资料逐一复核数据和创新表述'),
    'control': ('建立 I/O 点表，记录传感器、执行元件、信号和初始状态', '列出状态转换、启动许可、互锁、急停和复位条件', '逐项审查异常处置和防误启动条件，不作为投产程序'),
}
_STANDARD = frozenset(_STEPS) - {'control'}
_CUSTOM = ('列明所需输入、依赖步骤及缺失信息', '按步骤要求分解工作，记录方法、输出对象和判断依据', '将交付物与每条验收标准一一配对，注明证据来源')
_TYPES = {
    'course': ('课程设计', '按教师任务书和教材方法展开，保留单位、公式代入、选型依据及图文一致性检查。', '记录教材版次、章节或课件页码，说明独立复算过程'),
    'thesis': ('毕业设计', '明确研究问题、相关工作、对照基线、研究方法与验证路线，区分引用成果、本人贡献和局限。', '记录可核实文献、可复现条件、原始数据位置和误差来源'),
}
_PLANS = [
    ('A', '主方案', '按原始设计思路实现必需功能，记录直接约束'),
    ('B', '简化方案', '尝试合并功能或选用通用组件，检查是否牺牲关键性能'),
    ('C', '替代构型', '改变运动转换或模块划分，对比接口、动作协调和维护空间'),
    ('D', '差异化方案', '围绕一个可验证的技术问题改变结构关系，提出替代实现'),
]


def _clean(value):
    return re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]', '', str(value or '')).strip()


def _level(p):
    n = p.get('level', 1)
    if isinstance(n, bool) or n not in range(1, 6):
        raise ValueError('请选择 1 至 5 档设计深度')
    return int(n)


def _parts(text):
    return [v.strip() for v in re.split('[；;\n]', _clean(text)) if v.strip()]


def _checks(p, step):
    items = [item for lv in LEVELS[:_level(p)] for item in lv['checks']]
    items.append(_TYPES[p.get('projectType', 'course')][2])
    items.append(_STEPS.get(step['id'], _CUSTOM)[2])
    return items + _parts(step.get('criteria'))


def instruction(p, step):
    """供模型调用的逐步要求；不向非方案步骤重复索取整套方案。"""
    n = _level(p)
    level = LEVELS[n-1]
    mode, academic, _ = _TYPES[p.get('projectType', 'course')]
    first, second, _ = _STEPS.get(step['id'], _CUSTOM)
    count = level['plans']
    design = (f'本步给出 {count} 个实现方案，分别说明构成、动作、限制和验证方法。'
              + ('比较取舍，标出推荐方案及理由。' if count > 1 else '不额外增加无关机构。'))
    return '\n'.join([
        f'{mode} · L{n} {level["name"]}。{level["desc"]}', academic,
        '仅以当前课题和提供的资料为依据，不能套用无关示例或擅自更换用户选定的机构。',
        '课题要求：' + (_clean(p.get('requirements')) or '按任务书，缺失项列为待确认'),
        f'本步「{_clean(step.get("name"))}」：{first}；{second}。',
        design if step['id']=='design' else f'项目方案阶段目标 {count} 案，本步以已选方案为准，未定事项先列明。',
        '按本步相关性复核：' + '；'.join(_checks(p, step)),
        '缺少依据时提出补充资料或验证方法。不虚构文献、实验、文件或专利结论，不以复杂度代替安全审查。',
    ])


def _matrix(title, columns, rows):
    def line(values):
        return '| ' + ' | '.join(_clean(v).replace('|', '\\|').replace('\n', ' ') or '待填' for v in values) + ' |'
    return '\n'.join([f'## {title}', '', line(columns), line(['---']*len(columns)), *(line(row) for row in rows)])


def _worksheets(p):
    n = _level(p)
    reqs = _parts(p.get('requirements')) or ['摘录任务书中必须满足的指标、单位和边界条件']
    yield '01-任务追踪', _matrix('按原文记录硬约束，不用猜测值替代', ['编号','任务要求','出处','对应设计/成果','复核依据','状态'],
                                [(f'R{i:02d}',x,'','','','待核') for i,x in enumerate(reqs,1)])
    if n>=2:
        yield '02-方案比选', _matrix('先排除违反硬约束的方案，再比较性能与成本', ['编号','方向','设计问题','构成与工作原理','硬约束','成本/装拆','结论'],
                                  [(*plan,'','待核','','待定') for plan in _PLANS[:LEVELS[n-1]['plans']]])
    if n>=3:
        yield '03-接口与时序', _matrix('核对模块边界，记录每个动作窗口', ['阶段','前置条件','输入模块 → 输出模块','位移/载荷','允许窗口','避让与互锁','证据'],
                                      [(phase,'','','','','','') for phase in ['初始状态','工作动作','动作切换','复位或停止']])
    if n>=4:
        yield '04-风险与验证', _matrix('以下是排查方向，不表示已发生故障', ['排查场景','可能失效及后果','预防措施','验证方法','通过条件','实测依据','状态'],
                                      [(case,'','','','','','待评估') for case in ['额定工况','启动与停机','误操作或异常输入','公差累积','维护与更换']])
    if n>=5:
        yield '05-创新对照', _matrix('逐项对照公开资料，不构成查新或授权判断', ['对照方向','公开文献及位置','已有特征','本方案差异','技术问题','可测效果','验证方法'],
                                    [(item,'','','','','','') for item in (p.get('improvements') or ['关键结构','部件之间的连接关系','可替代实现'])])
    if p.get('projectType')=='thesis':
        yield '毕设-研究证据', _matrix('为论文与答辩保留可追溯材料', ['研究环节','待回答问题','方法和条件','原始证据/文献位置','结论或局限'],
                                    [(phase,question,'','','') for phase,question in [('文献','已有方案的限制是什么？'),('对照','选择何种基线，如何保证可比？'),('验证','哪些指标可以复现，误差从何而来？'),('贡献','哪些内容由本人完成，结论适用范围是什么？')]])


def _document(path, title, sections):
    if path.suffix=='.docx':
        from docx import Document
        from docx.oxml.ns import qn
        from docx.shared import Mm, Pt, RGBColor
        doc = Document()
        page = doc.sections[0]
        page.page_width, page.page_height = Mm(210), Mm(297)
        page.left_margin = page.right_margin = Mm(24)
        page.top_margin = page.bottom_margin = Mm(22)
        for key,size,color in [('Title',21,'203C40'),('Heading 1',15,'09695E'),('Normal',11,'263C42')]:
            style = doc.styles[key]
            style.font.name = 'Arial'
            style.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'微软雅黑')
            style.font.size = Pt(size)
            style.font.color.rgb = RGBColor.from_string(color)
            style.paragraph_format.space_after = Pt(6)
        doc.add_heading(title,0)
        for heading, text in sections:
            doc.add_heading(heading,1)
            for line in text.splitlines():
                doc.add_paragraph(line)
        doc.save(str(path))
    else:
        markdown = path.suffix=='.md'
        blocks = [('# ' if markdown else '') + title]
        for heading,text in sections:
            blocks.append(('## ' if markdown else '')+heading+'\n\n'+text)
        path.write_text('\n\n'.join(blocks)+'\n',encoding='utf8')


def export(p, step, folder, answer, sources, message):
    """Write a scope packet in this run's folder, never executing model output."""
    n = _level(p)
    level = LEVELS[n-1]
    mode, academic, _ = _TYPES[p.get('projectType', 'course')]
    folder = Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    key = step['id']
    name = _clean(step.get('name')) or '自定义步骤'
    title = _clean(p.get('title')) or '未命名课题'
    heading = f'{title} · {name}'
    text_step = p.get('kind')=='custom' or key not in _STANDARD
    fmt = step.get('format') or 'md'
    if text_step and fmt not in ('md','txt','docx'):
        raise ValueError('文本任务支持 Markdown、TXT 或 DOCX')
    badge = f'{mode} · L{n} {level["name"]} · 方案阶段目标 {level["plans"]} 案'
    first, second, third = _STEPS.get(key,_CUSTOM)
    parts = [('设计范围', '\n'.join([badge,level['desc'],academic])),
             ('任务输入', '\n'.join([f'{k}：{_clean(v) or "待补充"}' for k,v in [
                 ('课题要求',p.get('requirements')),('设计思路',p.get('idea')),('步骤指令',step.get('prompt')),
                 ('本次补充',message),('交付物与验收标准',step.get('criteria'))]])),
             ('本步工作', f'1. {first}。\n2. {second}。\n3. {third}。')]
    if key=='design':
        parts.append(('构型探索方向（待设计）','\n'.join(f'{code}　{label}：{hint}。' for code,label,hint in _PLANS[:level['plans']])))
    checks = _checks(p,step)
    summary = [badge, f'{len(checks)} 项待复核']
    if key=='design':
        sheets = list(_worksheets(p))
        for filename,table in sheets:
            (folder/(filename+'.md')).write_text(f'# {title} · {filename}\n\n{badge}\n\n{table}\n',encoding='utf8')
        summary.append(f'{len(sheets)} 份可填写工作表')
    _document(folder/'分级设计与复核清单.md', heading, parts+[
        ('待复核项（勾选前请记录证据）','\n'.join('- [ ] '+x for x in checks)),
        ('复核记录','依据与位置：____　复核人：____　日期：____　结论：待复核')])
    if text_step:
        stem = re.sub(r'[^\w\u4e00-\u9fff -]+','_',name)[:32].strip() or '自定义'
        dest = folder/f'任务-{stem}.{fmt}'
        answer = _clean(answer)
        if answer:
            parts.append(('模型草稿（待核实）',answer))
        else:
            parts.append(('离线工作底稿（未调用模型）','输入或假设：____\n采用方法及理由：____\n方案、计算或分析过程：____\n拟交付内容及证据位置：____\n未解决问题和下一步：____'))
        parts.append(('逐项复核','\n'.join(f'{j}. {x}　依据：____' for j,x in enumerate(checks,1))))
        if _clean(sources):
            parts.append(('本步资料摘录（以原件为准）',_clean(sources)))
        _document(dest,heading,parts)
        summary.append(('模型草稿' if answer else '离线工作底稿')+'：'+dest.name)
    return '；'.join(summary)
