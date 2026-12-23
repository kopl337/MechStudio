"""Per-request, observable execution events; never expose provider internals."""
from contextvars import ContextVar
import json
import time

sink=ContextVar('progress',default=None)
usage=ContextVar('usage',default=None)


def capture_usage(item):
    counts=item.get('usage') or {}
    if isinstance(counts,dict):
        values={k:counts[k] for k in ('prompt_tokens','completion_tokens','total_tokens') if type(counts.get(k)) is int}
        if values:usage.set(values)


def emit(message,kind='stage'):
    send=sink.get()
    if send:send(kind,message)


def receive(response,key):
    if response.headers.get_content_type()!='text/event-stream':
        result=json.loads(response.read(2000000))
        capture_usage(result)
        if result['choices'][0].get('finish_reason')=='length':raise StreamError('输出达到长度上限，请调整输出预留。')
        text=result['choices'][0]['message']['content']
        if not isinstance(text,str) or not text.strip():raise ValueError
        text=text.replace(key,'[已隐藏]') if len(key)>6 else text
        emit('收到完整回复（非流式）')
        emit(text,'delta')
        return text
    emit('已连接，等待首段回复')
    chunks=[];total=0;done=False;pending='';started=time.monotonic()
    for raw in response:
        total+=len(raw)
        if total>16000000 or time.monotonic()-started>900:
            raise StreamError('回复过长或超过 15 分钟，已停止接收。请缩小任务范围。')
        if not raw.startswith(b'data:'):continue
        data=raw[5:].strip()
        if data==b'[DONE]':done=True;break
        if not data:continue
        item=json.loads(data)
        capture_usage(item)
        if item.get('error'):raise StreamError('模型端报告流式请求错误，请检查接口和额度。')
        for choice in item.get('choices') or []:
            if choice.get('index',0)!=0:continue
            finish=choice.get('finish_reason')
            if finish in ('length','content_filter'):
                raise StreamError('回复被服务商截断，未将部分结果作为完成稿。请缩短请求或检查模型参数。')
            if finish=='stop':done=True
            text=(choice.get('delta') or {}).get('content')
            if not isinstance(text,str) or not text:continue
            if not chunks:emit('正在接收模型回复')
            chunks.append(text)
            pending+=text
            if len(key)>6:
                pending=pending.replace(key,'[已隐藏]')
                keep=next((i for i in range(min(len(key)-1,len(pending)),0,-1) if pending.endswith(key[:i])),0)
            else:keep=0
            if len(pending)>keep:emit(pending[:len(pending)-keep],'delta')
            pending=pending[len(pending)-keep:]
    if pending:emit(pending,'delta')
    if not done:raise StreamError('连接提前中断，未将部分回复作为完成稿。')
    result=''.join(chunks)
    if not result.strip():raise StreamError('未收到可显示的模型正文，请检查模型或改用非流式模式。')
    return result.replace(key,'[已隐藏]') if len(key)>6 else result


class StreamError(ValueError):
    pass
