"""Read only Word 97–2003 main-story text; never run macros or open Word."""
import io
import re
import struct
import olefile


def u32(data,pos):
    return struct.unpack_from('<I',data,pos)[0]


def _pieces(word,table):
    # FIB ccpText and fcClx/lcbClx (FibRgFcLcb97 pair 33).
    count=u32(word,76)
    pos,size=struct.unpack_from('<II',word,418)
    end=pos+size
    if end>len(table) or count>32000000:raise ValueError
    while pos<end and table[pos]==1:
        pos+=3+struct.unpack_from('<H',table,pos+1)[0]
    if pos+5>end or table[pos]!=2:raise ValueError
    length=u32(table,pos+1);pos+=5
    if length<4 or (length-4)%12 or pos+length>end:raise ValueError
    n=(length-4)//12
    if n>500000 or u32(table,pos)!=0:raise ValueError
    records=pos+4*(n+1)
    chunks=[]
    for i in range(n):
        a,b=struct.unpack_from('<II',table,pos+4*i)
        if a>=count:break
        if b<a:raise ValueError
        fc=u32(table,records+i*8+2)
        compressed=bool(fc&0x40000000)
        offset=(fc&0x3fffffff)//(2 if compressed else 1)
        stop=offset+(min(count,b)-a)*(1 if compressed else 2)
        if stop>len(word):raise ValueError
        chunks.append(word[offset:stop].decode('cp1252' if compressed else 'utf-16-le','replace'))
    if u32(table,pos+4*n)<count:raise ValueError
    return ''.join(chunks)


def read_doc(raw):
    if not raw.startswith(olefile.MAGIC):
        raise ValueError('这不是标准 Word 97–2003 DOC，可能是 RTF 或网页格式。请用 Word 或 WPS 另存为 DOCX 后导入。')
    try:
        with olefile.OleFileIO(io.BytesIO(raw)) as ole:
            if ole.exists('EncryptedPackage'):raise PermissionError
            word=ole.openstream('WordDocument').read()
            ident,version=struct.unpack_from('<HH',word)
            flags=struct.unpack_from('<H',word,10)[0]
            if flags&0x8100:raise PermissionError
            if ident!=0xa5ec or version<0xc1:raise ValueError
            table=ole.openstream('1Table' if flags&0x200 else '0Table').read()
            text=_pieces(word,table)
    except PermissionError:
        raise ValueError('旧版 DOC 已加密，请在 Word 中正常打开并另存为未加密的 DOCX。') from None
    except Exception:
        raise ValueError('无法读取该 DOC 的正文，请用 Word 或 WPS 打开后另存为 DOCX。') from None
    # Keep visible field results rather than the embedded field instructions.
    text=re.sub(r'\x13[^\x13\x14\x15]*[\x14\x15]','',text)
    text=re.sub(r'[\r\v\f]+','\n',text).replace('\x07','\t').replace('\x01','[图片或对象]')
    return re.sub(r'[\x00-\x06\x08\x0e-\x1f]','',text).strip()
