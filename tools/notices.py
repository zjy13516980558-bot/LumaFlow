"""Inventory licenses supplied by this Python installation and its wheels."""
from importlib.metadata import distributions
from pathlib import Path
from sys import base_prefix,prefix,version
import re,shutil
ROOT=Path(__file__).resolve().parents[1]

def collect():
    dest=ROOT/'notices'
    dest.mkdir(exist_ok=True)
    lines=['本机构建环境和可用许可文件','含构建工具。下列依赖不一定都包含在可执行程序中。','',
           'Python '+version.split()[0]]
    source=Path(base_prefix)/'LICENSE.txt'
    if source.is_file():
        shutil.copyfile(source,dest/'Python-LICENSE.txt')
        lines.append('  Python-LICENSE.txt')
    for dist in sorted(distributions(path=[str(Path(prefix)/'Lib/site-packages')]),key=lambda f:f.name.lower()):
        safe=re.sub(r'[^A-Za-z0-9_.-]+','_',dist.name)
        lines.extend(('',dist.name+' '+dist.version))
        seen=set()
        for f in sorted(dist.files or []):
            if len(f.parts)<2 or not f.parts[0].endswith('.dist-info') or '..' in f.parts:continue
            if not ('licens' in f.parts[1].lower() or f.name.lower().startswith(('licens','copying','notice','authors'))):continue
            src=Path(dist.locate_file(f))
            if not src.is_file():continue
            if src.read_bytes() in seen:continue
            seen.add(src.read_bytes())
            filename=f"{safe}/{len(seen):02d}-{re.sub('[^a-zA-Z0-9_.-]','_',f.name)[:54]}"
            (dest/safe).mkdir(exist_ok=True)
            shutil.copyfile(src,dest/filename)
            lines.append('  '+filename+'    '+str(f).split('/',1)[-1])
        if not seen:
            declared=dist.metadata.get('License-Expression') or dist.metadata.get('License') or 'unavailable'
            lines.append('  安装包未提供单独的许可文件，元数据标注为 '+declared)
    (dest/'清单.txt').write_text('\n'.join(lines)+'\n','utf-8-sig')
    print('Notices',sum(1 for f in dest.rglob('*') if f.is_file()))
if __name__=='__main__':collect()
