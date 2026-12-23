import io
import json
import unittest
from email.message import Message
import progress


class Stream(unittest.TestCase):
    def response(self,*lines):
        data=io.BytesIO(b''.join(b'data: '+json.dumps(line).encode()+b'\n\n' for line in lines))
        data.headers=Message();data.headers['Content-Type']='text/event-stream; charset=utf-8'
        return data

    def test_incomplete(self):
        partial={'choices':[{'delta':{'content':'部分结果'}}]}
        with self.assertRaisesRegex(progress.StreamError,'中断'):
            progress.receive(self.response(partial),'mock-key')
        with self.assertRaisesRegex(progress.StreamError,'截断'):
            progress.receive(self.response(partial,{'choices':[{'finish_reason':'length'}]}),'mock-key')

    def test_public_content_only(self):
        events=[];token=progress.sink.set(lambda kind,value:events.append(value))
        try:
            segments=[{'choices':[{'delta':{'content':v,'reasoning_content':'private'}}]} for v in ['示例mock-','key结论']]
            response=self.response(*segments,{'choices':[{'finish_reason':'stop'}]})
            self.assertEqual(progress.receive(response,'mock-key'),'示例[已隐藏]结论')
            self.assertNotIn('mock-key',''.join(events));self.assertNotIn('private',''.join(events))
        finally:progress.sink.reset(token)
