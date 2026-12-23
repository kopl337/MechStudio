"""Editable presentation for free-form topics, with no assumed mechanism."""
import re
from engineering import _clean, _short


def deck(p, folder, answer):
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import MSO_AUTO_SIZE
    doc=Presentation()
    doc.slide_width=Inches(13.33)
    doc.slide_height=Inches(7.5)
    pages=[(p['title'],['毕业设计' if p.get('projectType')=='thesis' else '课程设计', '答辩草稿 · 待复核']),
           ('设计任务与约束',[p.get('requirements') or '请补充任务书的定量指标及允许偏差。',p.get('idea') or '请补充设计思路与选型理由。'])]
    if _clean(answer):
        for block in re.split(r'(?m)^#{1,3}\s+',_clean(answer)):
            lines=[line.strip(' -*\t') for line in block.splitlines() if line.strip()]
            if not lines:continue
            title=lines.pop(0) if len(lines)>1 else '设计要点'
            for i in range(0,len(lines),4):pages.append((title,lines[i:i+4]))
    else:
        pages.extend([('方案与工作原理',['输入条件与输出动作','候选方案及取舍依据','工作循环与关键接口']),
                      ('关键设计与校核',['填入载荷、单位、计算方法和数据来源。','对照判据列出设计值、允许值与裕量。']),
                      ('创新点与验证',['原有问题与结构改进','可测量的效果、验证方法和未确认项'])])
    pages.append(('结论与后续工作',['逐项回应任务书，区分计算、仿真和实测。','列出仍需验证的工况和改进方向。']))
    rgb=RGBColor.from_string
    for i,(title,lines) in enumerate(pages):
        slide=doc.slides.add_slide(doc.slide_layouts[6]);bg=slide.background.fill;bg.solid()
        dark=i in (0,len(pages)-1);bg.fore_color.rgb=rgb('183539' if dark else 'F7F8F5')
        def text(x,y,w,h,body,size,accent=False):
            frame=slide.shapes.add_textbox(*map(Inches,(x,y,w,h))).text_frame
            frame.word_wrap=True;frame.auto_size=MSO_AUTO_SIZE.NONE
            r=frame.paragraphs[0].add_run();r.text=_clean(body);r.font.name='Microsoft YaHei';r.font.size=Pt(size)
            r.font.bold=accent or size>=28
            r.font.color.rgb=rgb(('FFBE58' if dark else '007568') if accent else ('FFFFFF' if dark else '193539'))
        text(.7,.45,11.9,.5,f'MECH STUDIO   /   {i+1:02d}     ·     设计答辩草稿',14,True)
        text(.7,1.15,12,1.1,_short(title,25),29)
        for j,line in enumerate(lines):
            y=2.4+j*1.08
            marker=slide.shapes.add_shape(MSO_SHAPE.OVAL,*map(Inches,(.82,y+.15,.16,.16)))
            marker.fill.solid();marker.fill.fore_color.rgb=rgb('FFB344');marker.line.fill.background()
            text(1.16,y,11.25,1.03,_short(line,68),19)
        slide.notes_slide.notes_text_frame.text=_clean(title+'\n'+'\n'.join(lines))
    doc.save(folder/'答辩草稿.pptx')
