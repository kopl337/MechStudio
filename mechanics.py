"""Preliminary kinematics and static load analysis for the template mechanisms.

This module is deliberately local and deterministic. It does not start Adams,
Abaqus or CalculiX and never presents the analytical result as an FEA result.
The generated CAE task card tells a user/agent what to verify with those tools.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import engineering


KINDS = {'gear': '齿轮减速', 'slider': '曲柄滑块', 'belt': '带式输送', 'feeder': '分度送料'}


def _f(value, digits=4):
    if value is None:
        return '待定'
    if isinstance(value, int):
        return str(value)
    if not math.isfinite(value):
        return '超出数值范围'
    if value and (abs(value) < 0.001 or abs(value) >= 1e6):
        return f'{value:.4g}'
    return f'{value:.{digits}f}'.rstrip('0').rstrip('.') or '0'


def _export(folder, name, text):
    (Path(folder) / name).write_text(text, encoding='utf8')


def study(p):
    """Return the calculated motion/load assumptions without writing files."""
    a = engineering._study(p)
    kind = p.get('kind', 'gear')
    row = {
        'kind': kind, 'label': KINDS.get(kind, kind),
        'input_rpm': a.rpm, 'output_rpm': a.n, 'ratio': a.ratio,
        'power_kw': a.power, 'efficiency': a.eff, 'service': a.service,
        'input_torque_nm': a.tm, 'work_torque_nm': a.torque,
        'design_torque_nm': a.td, 'output_torque_nm': a.out,
        'speed_error_pct': a.err, 'rated_margin_pct': a.margin,
        'notes': [], 'samples': [],
    }
    row['notes'].append('工作端按与减速器输出轴同轴直联估算；工况系数 K 仅计一次。')
    if kind == 'gear':
        row.update({
            'pitch_d1_mm': a.d1, 'pitch_d2_mm': a.d2, 'center_mm': a.center,
            'pair_ratio': a.pair, 'module_mm': a.module, 'face_width_mm': a.width,
            'pitch_velocity_m_s': math.pi * a.d1 * a.rpm / 60000,
            'mesh_frequency_hz': a.z1 * a.rpm / 60,
            'tangential_force_n': 2000 * a.td / a.d2,
            'radial_force_n': 2000 * a.td / a.d2 * math.tan(math.radians(20)),
            'line_load_n_mm': (2000 * a.td / a.d2) / a.width,
            'bearing_reaction_n': math.hypot(2000 * a.td / a.d2, 2000 * a.td / a.d2 * math.tan(math.radians(20))) / 2,
        })
        row['notes'].append('一级齿轮副按工作端末级估算；标准 20° 压力角，忽略重合度、制造误差与冲击。')
        row['notes'].append('轴承反力按齿轮位于两轴承跨中、两支承对称分担载荷估算，不代表轴承寿命计算。')
        row['samples'].append(dict(angle_deg=0, time_s=0, x_mm=None, v_m_s=None, a_m_s2=None,
                                   force_n=row['tangential_force_n'], note='稳态名义切向力，非时域采样'))
    elif kind == 'slider':
        stroke = float(p.get('stroke', 0))
        r = stroke / 2
        L = 4 * r  # 未给出连杆长度时采用的明确假设；CAE 任务卡中要求用户替换
        omega = 2 * math.pi * a.n / 60
        max_v = max_a = 0.0
        max_force = 0.0
        # 死点附近的理想静力换算会趋向无穷，不能当成设计载荷；排除靠近死点的角度
        dead_sin = 0.25  # 约 ±14.5°
        for deg in range(0, 361, 2):
            th = math.radians(deg)
            s = math.sqrt(L * L - (r * math.sin(th)) ** 2)
            x = r * math.cos(th) + s
            dx_dth = -r * math.sin(th) - (r * r * math.sin(th) * math.cos(th)) / s
            d2x_dth2 = -r * math.cos(th) - (r * r * math.cos(2 * th)) / s - (r ** 4 * (math.sin(th) ** 2) * (math.cos(th) ** 2)) / (s ** 3)
            v = dx_dth * omega / 1000
            acc = d2x_dth2 * omega * omega / 1000
            max_v = max(max_v, abs(v))
            max_a = max(max_a, abs(acc))
            force = 1000 * a.td / abs(dx_dth) if abs(math.sin(th)) >= dead_sin else None
            if force is not None:
                max_force = max(max_force, force)
            row['samples'].append(dict(angle_deg=deg, time_s=0 if not omega else th / omega, x_mm=x, v_m_s=v,
                                       a_m_s2=acc, force_n=force, note='' if force is not None else '死点 ±14.5° 内不报静力值'))
        row.update({
            'crank_radius_mm': r, 'connecting_rod_mm': L, 'stroke_mm': stroke,
            'max_velocity_m_s': max_v, 'max_acceleration_m_s2': max_a,
            'max_pressure_angle_deg': math.degrees(math.asin(min(1, r / L))),
            'max_slider_force_n': max_force,
            'crank_angle_count': len(row['samples']),
        })
        row['notes'].append('连杆长度未在界面中给出，初算暂按 L=4r；曲柄滑块采用对心、刚性连杆、忽略摩擦和惯量。')
        row['notes'].append('力由虚功 F=T/(dx/dθ) 估算；死点附近静力换算出现奇点，峰值仅供参考。')
    elif kind == 'belt':
        row.update({
            'pitch_d1_mm': a.d1, 'pitch_d2_mm': a.d2, 'center_mm': a.center,
            'belt_speed_m_s': math.pi * a.d1 * a.rpm / 60000,
            'effective_force_n': 2000 * a.td / a.d2,
            'tight_force_n': 2 * (2000 * a.td / a.d2),
            'slack_force_n': 2000 * a.td / a.d2,
            'pair_ratio': a.pair,
        })
        row['notes'].append('初算把 d1/d2 当作带轮节径；假定张紧比 F1/F2=2，未计滑差、包角和离心张力。')
        row['samples'].append(dict(angle_deg=0, time_s=0, x_mm=None, v_m_s=row['belt_speed_m_s'], a_m_s2=None,
                                   force_n=row['effective_force_n'], note='稳态有效圆周力'))
    else:  # feeder
        stops = int(a.stops)
        cycle = 60 / a.n
        row.update({
            'stops': stops, 'index_angle_deg': 360 / stops,
            'cycle_time_s': cycle, 'station_time_s': cycle / stops,
            'cycle_frequency_hz': a.n / 60,
        })
        if p.get('stroke'):
            row['stroke_mm'] = a.stroke
            row['nominal_output_force_n'] = 2000 * a.td / a.stroke
        row['notes'].append('分度盘按等分停歇节拍估算；推料力仅在给定行程时按曲柄半径 S/2 的等效力臂估算。')
        row['samples'].append(dict(angle_deg=0, time_s=0, x_mm=None, v_m_s=None, a_m_s2=None,
                                   force_n=row.get('nominal_output_force_n'), note='稳态节拍参数，非分度曲线'))
    return a, row


def calculate(p):
    """Plain-text preliminary result used in model prompts and reports."""
    if p.get('kind') == 'custom':
        return ('自由课题未提供参数化机构。请给出机构简图、质量/惯量、材料、约束、载荷谱、'
                '摩擦与驱动曲线，再进入 Adams/Abaqus/CalculiX 的建模与验证。')
    a, row = study(p)
    lines = [
        f'运动与受力初算｜{row["label"]}｜{_f(row["input_rpm"])} → {_f(row["output_rpm"])} r/min，总比 {_f(row["ratio"])}',
        f'电机输入转矩 T电={_f(a.tm)} N·m；工作端设计转矩 T设=K×T工={_f(a.td)} N·m；折算输出转矩 T折={_f(a.out)} N·m；容量裕量 {_f(a.margin,2)}%。',
    ]
    if row['kind'] == 'gear':
        lines += [
            f'分度圆 d1={_f(a.d1)} mm，d2={_f(a.d2)} mm，中心距 {_f(a.center)} mm；一级速比 {_f(a.pair)}。',
            f'节线速度 {_f(row["pitch_velocity_m_s"])} m/s；啮合频率 {_f(row["mesh_frequency_hz"])} Hz。',
            f'按工作端末级估算：切向力 Ft={_f(row["tangential_force_n"])} N，径向力 Fr={_f(row["radial_force_n"])} N，线载荷 {_f(row["line_load_n_mm"])} N/mm。',
            f'跨中对称两轴承单侧反力约 {_f(row["bearing_reaction_n"])} N（仅名义估算）。',
        ]
    elif row['kind'] == 'slider':
        lines += [
            f'曲柄半径 r={_f(row["crank_radius_mm"])} mm，暂取连杆 L={_f(row["connecting_rod_mm"])} mm（L=4r），'
            f'最大压力角约 {_f(row["max_pressure_angle_deg"],2)}°。',
            f'180 个角度点：最大滑块速度 {_f(row["max_velocity_m_s"])} m/s，最大加速度 {_f(row["max_acceleration_m_s2"])} m/s²。',
            f'由虚功估算的非死点最大滑块力约 {_f(row["max_slider_force_n"])} N；死点附近为奇点，需用 CAE 或动力学处理。',
        ]
    elif row['kind'] == 'belt':
        lines += [
            f'带速 {_f(row["belt_speed_m_s"])} m/s；有效圆周力 Fe={_f(row["effective_force_n"])} N；'
            f'假设 F1=2Fe、F2=Fe，紧边 {_f(row["tight_force_n"])} N、松边 {_f(row["slack_force_n"])} N。',
        ]
    else:
        lines += [
            f'工位数 {row["stops"]}，每工位转角 {_f(row["index_angle_deg"],2)}°；',
            f'工作循环 {_f(row["cycle_time_s"])} s，平均每工位 {_f(row["station_time_s"])} s。',
        ]
        if row.get('nominal_output_force_n') is not None:
            lines.append(f'按等效力臂 S/2 估算推料力约 {_f(row["nominal_output_force_n"])} N。')
    lines.append('以上是解析初算和运动学采样，不是 Adams/Abaqus/CalculiX 求解结果；材料、几何、摩擦、惯量和载荷谱齐全后，按 CAE 任务卡继续。')
    return '\n'.join(lines)


def _cae_card(p, row, generic=False):
    title = p.get('title', '未命名课题')
    kind = p.get('kind', 'custom')
    lines = [
        f'# CAE 仿真任务卡 · {title}',
        '',
        '## 范围',
        '本卡由 MechStudio 的运动与受力初算步骤生成。它给出待执行的建模/求解任务，**不表示已经完成真实仿真**。',
        '已随安装包提供 CAE-Agent-Hub 的 Adams、Abaqus 与 CalculiX 技能；是否可执行取决于本机软件、许可证、MCP/桥接器与用户授权。',
        '',
        '## 先确认的输入',
        '- 几何：零件图/STEP/装配关系、配合、接触副、材料和热处理。',
        '- 运动：驱动转速曲线、起停、方向、从动件质量与惯量、摩擦/阻尼。',
        '- 受力：工作阻力、载荷谱、预紧、冲击、支撑方式和边界条件。',
        '- 单位：mm、kg、s、rad、N、N·m；Adams 在 mm/kg/s 下重力约为 9806.65 mm/s²。',
        '',
        '## 运动仿真（Adams / 多体动力学）',
        '- 模型：刚体、转动副/移动副、驱动、重力、接触或弹簧阻尼（按需要）。',
        '- 检查：自由度、驱动约束、初始位置、单位、质量/惯量、关节轴方向。',
        '- 输出：位移/速度/加速度、关节反力、弹簧/接触力、能量和越界检查。',
        '- 证据：求解器退出状态、日志无致命错误、验证通过、完整时间区间的数值历史。',
        '',
        '## 力学仿真（Abaqus / CalculiX）',
        '- 有限元：材料本构、网格与收敛检查、边界条件、接触、载荷步和输出变量。',
        '- 先做静态强度/变形，再按需要做模态、瞬态动力学或疲劳；不要把初算载荷当作载荷谱。',
        '- 输出：位移、反力、名义应力/应变、安全裕量、网格敏感性；记录未收敛和假设。',
        '',
        '## 本次初算摘要',
    ]
    if generic:
        lines += ['- 当前是自由课题，平台未提供参数化机构数值；请先补充机构简图、质量/惯量、材料、约束和载荷。']
    else:
        lines += [f'- 机构：{row["label"]}；输入 {_f(row["input_rpm"])} r/min，输出 {_f(row["output_rpm"])} r/min，总比 {_f(row["ratio"])}。',
                  f'- 工作端设计转矩 {_f(row["design_torque_nm"])} N·m；折算输出转矩 {_f(row["output_torque_nm"])} N·m。']
        for note in row.get('notes', []):
            lines.append('- 初算假设：' + note)
    lines += [
        '',
        '## 必须回填的证据',
        '- [ ] 使用了哪个软件/求解器与版本；',
        '- [ ] 模型文件与输入文件位置；',
        '- [ ] 求解日志、退出码、收敛/时间步统计；',
        '- [ ] 与解析初算或手算的对比，差异原因；',
        '- [ ] 哪些结论仍需样机试验或厂家样本确认。',
        '',
        '## 相关技能',
        '- 运动：`adams-evidence-mbd`（需本地 Adams MCP/许可证）。',
        '- 力学：`abaqus` 及 `abaqus-static-analysis`、`abaqus-mesh`、`abaqus-job`、`abaqus-odb` 等；'
        '开放源码路线可用 `calculix-fem`、`calculix-modal-analysis`。',
    ]
    return '\n'.join(lines)


def report(p, folder, answer='', generic=False):
    """Write local samples, load estimates and a CAE hand-off card."""
    folder = Path(folder)
    if generic:
        _export(folder, 'CAE仿真任务卡.md', _cae_card(p, {}, generic=True))
        _export(folder, '运动采样.csv', 'angle_deg,time_s,x_mm,v_m_s,a_m_s2,force_N,note\n')
        _export(folder, '受力初算.csv', 'item,value,unit,note\n, , ,请先提供机构与载荷参数\n')
        _export(folder, '运动与受力分析.md', '# 运动与受力分析\n\n自由课题：请先补充机构简图、几何、材料、质量/惯量、载荷谱和驱动曲线。\n\n'
                + (answer or '') + '\n\n' + _cae_card(p, {}, generic=True))
        return '已生成自由课题 CAE 任务卡；等待补充机构、材料和载荷参数。'
    a, row = study(p)
    sample_path = folder / '运动采样.csv'
    with sample_path.open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['angle_deg', 'time_s', 'x_mm', 'v_m_s', 'a_m_s2', 'force_N', 'note'])
        for s in row['samples']:
            w.writerow([s['angle_deg'], _f(s['time_s']), _f(s['x_mm']), _f(s['v_m_s']), _f(s['a_m_s2']),
                        _f(s['force_n']), s['note']])
    force_rows = [
        ('输入转速', a.rpm, 'r/min', '电机额定转速'), ('输出转速', a.n, 'r/min', '按总比折算'),
        ('总传动比', a.ratio, '—', '用户参数'), ('输入转矩', a.tm, 'N·m', '9550×P/n'),
        ('工作端设计转矩', a.td, 'N·m', '工况系数 × 工作需求扭矩'), ('折算输出转矩', a.out, 'N·m', '电机转矩×总比×效率'),
        ('容量裕量', a.margin, '%', 'min(T折,T额)/T设−1'),
    ]
    for key, label, unit in [
        ('tangential_force_n', '切向力 Ft', 'N'), ('radial_force_n', '径向力 Fr', 'N'),
        ('line_load_n_mm', '齿面线载荷', 'N/mm'), ('bearing_reaction_n', '单轴承反力', 'N'),
        ('max_velocity_m_s', '最大滑块速度', 'm/s'), ('max_acceleration_m_s2', '最大滑块加速度', 'm/s²'),
        ('max_slider_force_n', '最大滑块力（非死点）', 'N'), ('belt_speed_m_s', '带速', 'm/s'),
        ('effective_force_n', '有效圆周力 Fe', 'N'), ('tight_force_n', '紧边力 F1', 'N'),
        ('slack_force_n', '松边力 F2', 'N'), ('nominal_output_force_n', '推料力估算', 'N'),
        ('index_angle_deg', '每工位转角', '°'), ('cycle_time_s', '工作循环', 's'),
        ('station_time_s', '每工位时间', 's'),
    ]:
        if row.get(key) is not None:
            force_rows.append((label, row[key], unit, '名义初算'))
    with (folder / '受力初算.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['item', 'value', 'unit', 'note'])
        for item in force_rows:
            w.writerow([item[0], _f(item[1]), item[2], item[3]])
    card = _cae_card(p, row)
    _export(folder, 'CAE仿真任务卡.md', card)
    md = ['# 运动与受力分析', '', calculate(p), '', '## CAE 任务卡', '', card, '']
    if answer:
        md += ['## 模型补充说明（待复核）', '', answer.strip(), '']
    _export(folder, '运动与受力分析.md', '\n'.join(md))
    return '已导出运动采样.csv、受力初算.csv、运动与受力分析.md 与 CAE仿真任务卡.md'


def _svg_chart(p, row):
    if row['kind'] != 'slider':
        return ''
    xs = [s['x_mm'] for s in row['samples']]
    vs = [s['v_m_s'] for s in row['samples']]
    fs = [s['force_n'] for s in row['samples'] if s['force_n'] is not None]
    width, height, pad = 760, 190, 36
    def series(vals, lo, hi):
        if hi <= lo:
            hi = lo + 1
        pts = []
        for i, v in enumerate(vals):
            x = pad + (width - 2 * pad) * i / max(1, len(vals) - 1)
            y = height - pad - (height - 2 * pad) * (v - lo) / (hi - lo)
            pts.append(f'{x:.1f},{y:.1f}')
        return ' '.join(pts)
    lo, hi = min(xs), max(xs)
    vlo, vhi = min(vs), max(vs)
    return (f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="曲柄滑块位移与速度曲线" '
            f'style="width:100%;height:auto;background:#f7faf8;border:1px solid #d6e4df;border-radius:8px">'
            f'<text x="{pad}" y="22" font-size="14" fill="#25484a">位移 x (mm) 与速度 v (m/s) · 0–360°</text>'
            f'<polyline points="{series(xs, lo, hi)}" fill="none" stroke="#0e7d70" stroke-width="2"/>'
            f'<polyline points="{series(vs, vlo, vhi)}" fill="none" stroke="#d58a27" stroke-width="2"/>'
            f'<text x="{pad}" y="{height - 10}" font-size="12" fill="#54706e">位移范围 {_f(lo,2)} ~ {_f(hi,2)} mm；速度范围 {_f(vlo,3)} ~ {_f(vhi,3)} m/s</text></svg>')


def preview(p):
    """Small HTML preview used by the workbench for the analysis step."""
    if p.get('kind') == 'custom':
        return '<pre>自由课题未提供参数化机构；请在步骤指令中补充机构简图、几何、材料、质量/惯量、载荷和驱动曲线。</pre>'
    a, row = study(p)
    cards = [
        ('机构', row['label']), ('输入 → 输出', f'{_f(a.rpm)} → {_f(a.n)} r/min'),
        ('总传动比', _f(a.ratio)), ('设计转矩', f'{_f(a.td)} N·m'),
    ]
    table = [
        ('电机输入转矩', f'{_f(a.tm)} N·m'), ('容量裕量', f'{_f(a.margin,2)} %'),
    ]
    if row['kind'] == 'gear':
        table += [('切向力 / 径向力', f'{_f(row["tangential_force_n"])} / {_f(row["radial_force_n"])} N'),
                  ('啮合频率', f'{_f(row["mesh_frequency_hz"])} Hz')]
    elif row['kind'] == 'slider':
        table += [('最大速度 / 加速度', f'{_f(row["max_velocity_m_s"])} m/s / {_f(row["max_acceleration_m_s2"])} m/s²'),
                  ('最大滑块力', f'{_f(row["max_slider_force_n"])} N（非死点）')]
    elif row['kind'] == 'belt':
        table += [('带速', f'{_f(row["belt_speed_m_s"])} m/s'), ('紧边 / 松边', f'{_f(row["tight_force_n"])} / {_f(row["slack_force_n"])} N')]
    else:
        table += [('循环 / 每工位', f'{_f(row["cycle_time_s"])} / {_f(row["station_time_s"])} s'),
                  ('每工位转角', f'{_f(row["index_angle_deg"],2)}°')]
    html = [f'<div style="padding:18px 22px;font-family:Microsoft YaHei,sans-serif;color:#173b3d">',
            '<h2 style="font-size:24px;margin:0 0 12px">运动与受力初算</h2>',
            '<div style="display:flex;gap:10px;flex-wrap:wrap">']
    for label, value in cards:
        html.append(f'<div style="min-width:150px;padding:10px 14px;border:1px solid #d6e4df;border-radius:10px;background:#f7faf8"><small style="color:#5a7574">{label}</small><div style="font-size:20px;font-weight:700">{value}</div></div>')
    html.append('</div><table style="margin-top:16px;border-collapse:collapse;width:100%">')
    for label, value in table:
        html.append(f'<tr><td style="padding:7px 4px;border-bottom:1px solid #e4eeeb;color:#526d6c">{label}</td><td style="padding:7px 4px;border-bottom:1px solid #e4eeeb;text-align:right;font-weight:600">{value}</td></tr>')
    html.append('</table>')
    if row['kind'] == 'slider':
        html.append(_svg_chart(p, row))
    html.append('<p style="font-size:13px;line-height:1.7;color:#506b6a">这是本地解析运动/受力初算；不是 Adams/Abaqus 求解结果。材料、几何、摩擦、惯量和载荷谱确认后，按“CAE仿真任务卡.md”继续。已随包提供 CAE-Agent-Hub 的 Adams、Abaqus、CalculiX 技能。</p>')
    for note in row.get('notes', []):
        html.append(f'<p style="font-size:13px;line-height:1.6;color:#506b6a">假设：{note}</p>')
    html.append('</div>')
    return ''.join(html)
