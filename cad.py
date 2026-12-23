"""Offline transmission study. Desktop COM is confined to exported, opt-in scripts."""
import json
import math
from pathlib import Path


SHEETS = {'小齿轮': '01 / PINION', '大齿轮': '02 / WHEEL', '输入轴': '03 / INPUT SHAFT', '传动装配': '04 / MESH LAYOUT'}


def _geometry(p):
    m, b, hole = (float(p[k]) for k in ('module', 'width', 'bore'))
    if not all(math.isfinite(n) and 0 < n <= 10000 for n in (m, b, hole)):
        raise ValueError('模数、齿宽、孔径须为有限正数，且不超过 10000 mm')
    gears = []
    for k in ('z1', 'z2'):
        z = int(p[k])
        if not 6 <= z <= 300 or z != float(p[k]):
            raise ValueError('直齿轮模板支持 6 至 300 的整数齿数')
        if hole >= m*(z-2.5):
            raise ValueError(f'孔径须小于 {k} 齿根圆直径 {m*(z-2.5):g} mm')
        gears.append(dict(teeth=z, module_mm=m, face_width_mm=b, bore_diameter_mm=hole,
                          pressure_angle_deg=20, involute_segments=6+int(p['level']),
                          pitch_mm=m*z, outside_mm=m*(z+2), root_mm=m*(z-2.5)))
    return gears, (gears[0]['pitch_mm']+gears[1]['pitch_mm'])/2, b+4*hole


def _save(folder, files):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    paths = [folder/name for name in files]
    if any(path.exists() for path in paths):
        raise FileExistsError('同名 CAD 产物已存在，请使用新目录以免覆盖。')
    for path, text in zip(paths, files.values()):
        with path.open('x', encoding='utf-8') as stream:
            stream.write(text)
    return paths


def plan(p, folder, answer):
    gears, a, length = _geometry(p)
    z1, z2 = (g['teeth'] for g in gears)
    extension = {
        'feeder': f"送料分度：按 {p['stops']} 工位布置，单步 {360/p['stops']:.4g}°；需补停歇比和负载。",
        'gear': '减速器：补输出轴、轴承、键及箱体，复核轴间距和润滑。',
        'slider': f"对心曲柄滑块：行程 {p['stroke']} mm，曲柄半径 {p['stroke']/2:g} mm；需补连杆长度和导轨。",
        'belt': '带传动：另定带型、带轮节径、中心距和张紧量；齿轮参数不能直接当带轮。',
    }[p['kind']]
    assumptions = ['本计划只建候选直齿传动级的三个独立零件，不生成整机、装配体或运动副。',
                   '零变位、20° 压力角、标准全齿高。齿面用弦段逼近，齿根过渡不是实际滚切轨迹。',
                   f"输入轴暂按光轴，公称直径等于孔径；长度=齿宽+4×孔径={length:g} mm。",
                   f"本级速比 {z2/z1:.5g}，若目标总速比为 {p['ratio']}，其余级需合计 {p['ratio']*z1/z2:.5g}。"]
    risks = [{'risk': '未核定材料、强度、侧隙、配合和公差', 'mitigation': '仅用于课程方案比较，不可据此加工。'}]
    if min(z1, z2) < 18:
        risks.append({'risk': '标准齿制存在根切风险', 'mitigation': '复核齿数或改用专门的变位设计。'})
    parts = [dict(name=name, type='spur', params=g, required=True) for name, g in zip(('小齿轮','大齿轮'), gears)]
    parts.append(dict(name='输入轴', type='shaft', params=dict(diameter_mm=float(p['bore']), length_mm=length), required=True))
    checks = [f'核对两轴平行、中心距 {a:g} mm；手动添加配合，检查整周干涉。',
              '重开核实孔径、宽度、齿数、单实体和草图约束；检查四视图及 STEP。', extension]
    data = dict(plan_version=1, source_brief=p['title']+'\n'+p['idea'], part_family='assembly',
                parameters={**p, 'center_distance_mm':a}, features=parts, status='review_required',
                operation_sequence=['new_part','external_spur_gear','shaft_extrusion','save_export_review'],
                assumptions=assumptions, risk_register=risks,
                review_plan=dict(expected_outputs=[x['name']+ext for x in parts for ext in ('.SLDPRT','.step')],
                                 views=['isometric','front','top','right'], checks=checks))
    summary = [p['title']+' · 建模执行摘要（待人工复核）', *assumptions,
               *[f"{part['name']}：{part['params']}" for part in parts],
               '在本目录打开终端；仅 Windows、SolidWorks 2026、Python 3.10+。缺包：python -m pip install pywin32 comtypes',
               r'优先使用随包的 bundled_skills\solidworks-automation\scripts，移动后可用 SW_SKILL_SCRIPTS 指定可信目录。',
               'python build_solidworks.py 仅预检，不启动 CAD；核对计划后用 python build_solidworks.py --run。',
               '按顺序新建两轮和光轴 → 保存、导出 → 只读重开、回读几何及预览。输出至新的 SW_ 时间目录。',
               '输入修改后请重新生成计划，避免派生尺寸过期。此处并未执行 COM 或验证成品。',
               *[r['risk']+'：'+r['mitigation'] for r in risks], *checks, '\n模型建议（仅供阅读，不作脚本指令）：', answer]
    from engine import BUNDLED
    script=_SW.replace('__BUNDLED_SW__',repr(str(BUNDLED/'solidworks-automation'/'scripts')))
    return _save(folder, {'design_plan.json':json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False),
                          'build_solidworks.py':script, '建模说明.txt':'\n'.join(summary)})


_SW = r'''"""Offline validation by default. --run explicitly enables desktop automation."""
import argparse, json, os, sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true')
    args = parser.parse_args()
    bundled = Path(__BUNDLED_SW__)
    scripts = Path(os.environ.get('SW_SKILL_SCRIPTS', bundled if bundled.is_dir() else Path.home()/'.dsh/skills/solidworks-automation/scripts'))
    if not (scripts/'sw_gear.py').is_file():
        raise SystemExit(f'缺少 SolidWorks 技能：{scripts}，请指定 SW_SKILL_SCRIPTS。')
    sys.path.insert(0, str(scripts))
    os.environ['SW_AUTO_INSTALL_DEPENDENCIES'] = 'off'
    from sw_preflight import run_preflight
    run_preflight(allow_install=False)
    from sw_gear import SpurGearSpec, calculate_external_spur_gear, create_external_spur_gear
    from sw_session import SolidWorksSession
    from sw_part import sketch, sketch_circle, extrude_boss
    from sw_sketch_quality import fully_define_sketch
    from sw_connect import mm
    from sw_review import collect_geometry_measurements, run_review
    data = json.loads((ROOT/'design_plan.json').read_text(encoding='utf-8'))
    parts = data['features']
    names = ('小齿轮', '大齿轮', '输入轴')
    if [x['name'] for x in parts] != list(names) or not data['review_plan']['checks']:
        raise ValueError('计划结构不完整，请重新生成。')
    specs = []
    for part in parts[:2]:
        p = part['params']
        spec = SpurGearSpec(**{k:p[k] for k in ('module_mm','teeth','face_width_mm','pressure_angle_deg','bore_diameter_mm','involute_segments')})
        geometry = calculate_external_spur_gear(spec)
        print(part['name'], geometry.evidence())
        specs.append(spec)
    shaft = parts[2]['params']
    if not 0 < shaft['length_mm'] <= 50000 or any(not 0 < s.bore_diameter_mm == shaft['diameter_mm'] for s in specs):
        raise ValueError('轴尺寸或孔径不匹配。')
    if not args.run:
        print('依赖及几何预检结束，未操作 CAD。确认后追加 --run。')
        return
    out = ROOT/datetime.now().strftime('SW_%Y%m%d_%H%M%S_%f')
    out.mkdir()
    with SolidWorksSession(version=2026) as session:
        for index, name in enumerate(names):
            model = session.new_part()
            if model is None:
                raise RuntimeError('新建失败，请检查零件模板')
            if index < 2:
                feature, _ = create_external_spur_gear(model, specs[index])
            else:
                with sketch(model, 'Front Plane') as sk:
                    sketch_circle(model, 0, 0, mm(shaft['diameter_mm']/2))
                    fully_define_sketch(model)
                feature = extrude_boss(model, sk, mm(shaft['length_mm']))
            if feature is None or not model.ForceRebuild3(False):
                raise RuntimeError(name+' 特征或重建失败')
            part, step = out/(name+'.SLDPRT'), out/(name+'.step')
            if not session.save(model, str(part)) or not session.export(model, str(step)):
                raise RuntimeError(name+' 保存或导出失败')
            if not all(f.is_file() and f.stat().st_size for f in (part, step)):
                raise RuntimeError(name+' 缺失导出文件')
            session.close(model)
            model = session.open(str(part), read_only=True, silent=True)
            measured = collect_geometry_measurements(model)
            (out/(name+'_geometry.json')).write_text(json.dumps(measured, ensure_ascii=False, indent=2), encoding='utf-8')
            report, path = run_review(model, str(out), basename=name, expected_outputs=[str(part),str(step)])
            print(path, report['evaluation'])
            width = specs[index].face_width_mm if index < 2 else shaft['length_mm']
            faces = measured['cylindrical_faces']
            if (measured['errors'] or not measured['envelope_mm'] or abs(measured['envelope_mm']['height']-width) > 0.05
                    or not any(f['internal']==(index < 2) and abs(f['diameter_mm']-shaft['diameter_mm']) < 0.01 for f in faces)
                    or report['evaluation']['status'] != 'pass'):
                raise RuntimeError(name+' 几何或预览检查异常，停止并人工复核。')
            session.close(model)
    print('请逐张检查四视图和参数，非制造交付：', out)


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        raise SystemExit(f'建模中止：{exc}。核对 SolidWorks 2026、技能路径和 python -m pip install pywin32 comtypes')
'''


def _profile(g, cx, phase):
    """Involute sampled from the base or root, plus tip/root arcs and radial relief."""
    z = g['teeth']
    alpha = math.radians(g['pressure_angle_deg'])
    rb = g['pitch_mm']*math.cos(alpha)/2
    rf, ra = g['root_mm']/2, g['outside_mm']/2
    lo, hi = (math.sqrt(max(0, (r/rb)**2-1)) for r in (rf, ra))
    n = g['involute_segments']
    flank = []
    for j in range(n+1):
        t = lo+(hi-lo)*j/n
        half = math.pi/(2*z)+math.tan(alpha)-alpha-t+math.atan(t)
        flank.append((rb*math.hypot(1,t), half))
    if rf < rb:
        flank.insert(0, (rf,flank[0][1]))
    pitch = math.tau/z
    root, tip = flank[0][1], flank[-1][1]
    tooth = [(r,-u) for r,u in flank]
    tooth += [(ra,tip*j/2) for j in (-1,0,1)]
    tooth += flank[::-1]
    tooth += [(rf,root+(pitch-2*root)*j/5) for j in range(1,5)]
    for i in range(z):
        for r,u in tooth:
            angle = phase+i*pitch+u
            yield cx+r*math.cos(angle), r*math.sin(angle)


def _sheet(name, gears, a, length):
    g = gears[int(name == '大齿轮')]
    shaft, mesh = name == '输入轴', name == '传动装配'
    r, h, b = g['outside_mm']/2, g['bore_diameter_mm']/2, g['face_width_mm']
    if shaft:
        left, right, top = 0, length+4*h, h
    elif mesh:
        left, right, top = -r, a+gears[1]['outside_mm']/2, max(r,gears[1]['outside_mm']/2)
    else:
        left, right, top = -r, 1.5*r+b, r
    unit = max((right-left)/240,top/76)
    x0, y0 = (left+right)/2-148.5*unit, -105*unit
    rows = []

    def emit(*pairs):
        rows.extend(f'{v:.12g}' if isinstance(v,float) else str(v) for v in pairs)

    def line(x,y,u,v,layer='OUTLINE'):
        emit(0,'LINE',8,layer,10,x,20,y,30,0,11,u,21,v,31,0)

    def circle(x,radius,layer):
        emit(0,'CIRCLE',8,layer,10,x,20,0,30,0,40,radius)

    def box(x,y,w,d,layer):
        for yy in (y,y+d):
            line(x,yy,x+w,yy,layer)
        for xx in (x,x+w):
            line(xx,y,xx,y+d,layer)

    def text(x,y,height,label):
        emit(0,'TEXT',8,'NOTES',10,x0+x*unit,20,y0+y*unit,30,0,40,height*unit,1,label)

    emit(0,'SECTION',2,'HEADER',9,'$ACADVER',1,'AC1009',9,'$EXTMIN',10,x0,20,y0,30,0,
         9,'$EXTMAX',10,x0+297*unit,20,y0+210*unit,30,0,9,'$LTSCALE',40,unit,0,'ENDSEC',
         0,'SECTION',2,'TABLES',0,'TABLE',2,'LTYPE',70,3)
    for kind,pattern in [('CONTINUOUS',()), ('CENTER',(8,-2,1,-2)), ('HIDDEN',(3,-1.5))]:
        emit(0,'LTYPE',2,kind,70,0,3,kind,72,65,73,len(pattern),40,sum(map(abs,pattern)))
        for value in pattern:
            emit(49,value)
    layers = ['0','FRAME','OUTLINE','BORE','CENTER','HIDDEN','NOTES']
    emit(0,'ENDTAB',0,'TABLE',2,'LAYER',70,len(layers))
    for layer,color in zip(layers,(7,8,7,7,1,4,7)):
        emit(0,'LAYER',2,layer,70,0,62,color,6,layer if layer in ('CENTER','HIDDEN') else 'CONTINUOUS')
    emit(0,'ENDTAB',0,'ENDSEC',0,'SECTION',2,'BLOCKS',0,'ENDSEC',0,'SECTION',2,'ENTITIES')
    box(x0,y0,297*unit,210*unit,'FRAME')
    for offset in (18,192):
        line(x0,y0+offset*unit,x0+297*unit,y0+offset*unit,'FRAME')
    text(6,198,5,'MECHSTUDIO   /   '+SHEETS[name])
    text(224,199,3,'CONCEPT     |     mm')
    line(left-6*unit,0,right+6*unit,0,'CENTER')
    if shaft:
        box(0,-h,length,2*h,'OUTLINE')
        circle(length+3*h,h,'OUTLINE')
        line(length+3*h,-h-4*unit,length+3*h,h+4*unit,'CENTER')
        note = f'PLAIN SHAFT     DIA {2*h:g}     LENGTH {length:g}'
    else:
        for i, wheel in enumerate(gears if mesh else [g]):
            cx = a*i
            phase = math.pi+math.pi/wheel['teeth'] if i else 0
            emit(0,'POLYLINE',8,'OUTLINE',66,1,10,0,20,0,30,0,70,1)
            for x,y in _profile(wheel,cx,phase):
                emit(0,'VERTEX',8,'OUTLINE',10,x,20,y,30,0)
            emit(0,'SEQEND',8,'OUTLINE')
            circle(cx,h,'BORE')
            circle(cx,wheel['pitch_mm']/2,'CENTER')
            end = wheel['outside_mm']/2+4*unit
            line(cx,-end,cx,end,'CENTER')
        if mesh:
            note = f"Z1/Z2 {g['teeth']}/{gears[1]['teeth']}    CENTERS {a:g}    2x CONCENTRIC BORE DIA {2*h:g}"
        else:
            box(1.5*r,-r,b,2*r,'OUTLINE')
            for y in (-h,h):
                line(1.5*r,y,right,y,'HIDDEN')
            note = f"Z {g['teeth']}    OD {2*r:g}    PITCH DIA {g['pitch_mm']:g}    ROOT DIA {g['root_mm']:g}    CONCENTRIC BORE DIA {2*h:g} THRU"
        note += f"    M {g['module_mm']:g}    PA 20 DEG    FACE {b:g}"
    text(6,7,min(3,275/len(note)),note)
    emit(0,'ENDSEC',0,'EOF')
    return '\n'.join(rows)+'\n'


def drawing(p, folder, answer):
    selected = p['drawings']
    if not selected or any(s not in SHEETS for s in selected):
        raise ValueError('请至少选择一张受支持的图纸。')
    dims = _geometry(p)
    files = {name+'.dxf':_sheet(name,*dims) for name in dict.fromkeys(selected)}
    files['plot_dwf.py'] = _PLOT.replace('__FILES__',repr(tuple(files)))
    files['出图说明.txt'] = '\n'.join([
        p['title']+' · 传动级方案图（非加工图）', *[s+'：'+SHEETS[s] for s in selected],
        'DXF R12；模型空间 1 单位 = 1 mm；图框随零件缩放。若视图为空请执行 ZOOM Extents。',
        'OUTLINE 外形，BORE 孔，CENTER 轴线/分度圆，HIDDEN 不可见边。图内为参数文字，非关联尺寸。',
        '标准直齿轮、离散渐开线及简化齿根；装配为中心距布置，不含箱体、轴承或其他执行机构。',
        '输入轴为假定光轴。未核实强度、侧隙、根切、配合、公差、干涉或打印效果。',
        '本次未生成 DWF。转换需 Windows、完整 AutoCAD（目标 2025）、DWF6 ePlot.pc3、Python 3.10+ 与 pywin32。',
        '先打开 AutoCAD 并退出所有命令，关闭同名图。在本目录用 python plot_dwf.py 预检；缺包用 python -m pip install pywin32。',
        '确认后用 python plot_dwf.py --run，按范围居中适配当前纸张，非固定打印比例。若失败可手动 PLOT 选择 DWF6 ePlot.pc3。',
        '核对输出目录内各页的图框、文字、线型及缩放，不能直接改扩展名。', '模型建议（不执行）：',answer])
    return _save(folder,files)


_PLOT = r'''"""Plot just the selected sheets. Without --run, do not connect to AutoCAD."""
import argparse
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILES = __FILES__
DEVICE = 'DWF6 ePlot.pc3'


def plot(app, source, target):
    docs = app.Documents
    if any(Path(docs.Item(i).Name).stem.casefold()==source.stem.casefold() for i in range(docs.Count)):
        raise RuntimeError('请先关闭同名图纸：'+source.name)
    doc = docs.Open(str(source), True)
    try:
        old = doc.GetVariable('BACKGROUNDPLOT')
        try:
            doc.SetVariable('BACKGROUNDPLOT', 0)
            doc.SetVariable('TILEMODE', 1)
            layout = doc.ActiveLayout
            layout.RefreshPlotDeviceInfo()
            choices = {v.casefold():v for v in layout.GetPlotDeviceNames()}
            if DEVICE.casefold() not in choices:
                raise RuntimeError('未安装 '+DEVICE+'，请检查打印机配置。')
            layout.ConfigName = choices[DEVICE.casefold()]
            layout.RefreshPlotDeviceInfo()
            layout.PlotType = 1  # acExtents
            layout.UseStandardScale = True
            layout.StandardScale = 0  # acScaleToFit
            layout.CenterPlot = True
            app.ZoomExtents()
            if not doc.Plot.PlotToFile(str(target)) or not target.is_file() or target.stat().st_size < 100:
                raise RuntimeError('PlotToFile 未生成有效文件：'+str(target))
            print('请打开复核：',target)
        finally:
            doc.SetVariable('BACKGROUNDPLOT',old)
    finally:
        doc.Close(False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true')
    args = parser.parse_args()
    import win32com.client
    import winreg
    with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r'AutoCAD.Application\CLSID') as key:
        winreg.QueryValueEx(key, '')
    for name in FILES:
        if not (ROOT/name).is_file():
            raise FileNotFoundError(name)
    if not args.run:
        print('DXF 与 COM 注册已检查。未连接 CAD；运行时另检查打印机：',DEVICE)
        return
    app = win32com.client.GetActiveObject('AutoCAD.Application')
    out = ROOT/datetime.now().strftime('DWF_%Y%m%d_%H%M%S_%f')
    out.mkdir()
    for name in FILES:
        plot(app,ROOT/name,(out/name).with_suffix('.dwf'))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        raise SystemExit(f'转换中止：{exc}。请检查 python -m pip install pywin32、AutoCAD 已启动且空闲、DWF 打印机。')
'''
