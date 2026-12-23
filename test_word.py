import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from docx import Document
import word_template as wt


class Template(unittest.TestCase):
    def test_report(self):
        for marker in [True,False]:
            with TemporaryDirectory(dir=Path.cwd()) as tmp:
                root=Path(tmp);doc=Document();doc.sections[0].header.paragraphs[0].text='学校页眉'
                doc.add_table(1,1).cell(0,0).text='{{课题名称}}'
                if marker:doc.add_paragraph('{{正文}}')
                doc.add_paragraph('附页');original=root/'cover.docx';doc.save(original)
                data=original.read_bytes();info=wt.register(root,original.name,data)
                self.assertEqual(info['marker'],marker)
                src=Document();src.add_heading('校核',1);src.add_table(1,1).cell(0,0).text='试验数据';src.save(root/'report.docx')
                out=Document(wt.apply(wt.resolve(root,info),root/'report.docx','夹具设计'))
                self.assertEqual(out.sections[0].header.paragraphs[0].text,'学校页眉')
                self.assertEqual([t.cell(0,0).text for t in out.tables],['夹具设计','试验数据'])
                self.assertEqual(out.paragraphs[-1].text,'附页' if marker else '校核')
                self.assertEqual(original.read_bytes(),data)


if __name__=='__main__':unittest.main()
