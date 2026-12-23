"""Offline validation by default. --run explicitly enables desktop automation."""
import argparse, json, os, sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true')
    args = parser.parse_args()
    bundled = Path('C:\\Users\\m1393\\Desktop\\课设\\总文件夹\\10 当前版\\MechStudio\\dist\\0.5\\MechStudio\\bundled_skills\\solidworks-automation\\scripts')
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
