"""Plot just the selected sheets. Without --run, do not connect to AutoCAD."""
import argparse
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILES = ('小齿轮.dxf', '大齿轮.dxf', '输入轴.dxf', '传动装配.dxf')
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
