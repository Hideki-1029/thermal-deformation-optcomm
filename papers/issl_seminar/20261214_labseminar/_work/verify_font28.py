from pathlib import Path
from pptx import Presentation
from lxml import etree
from zipfile import ZipFile
b=Path('before_font28.pptx');f=Path('font28.pptx');main=Path('../20261214_labseminar_takamoto.pptx')
p=Presentation(f);q=Presentation(b);bad=[];charts=0
for i,l in enumerate(p.slides):
 if i>=23:
  assert etree.tostring(l._element)==etree.tostring(q.slides[i]._element)
  continue
 for a in l._element.xpath('.//a:rPr'):
  if int(a.get('sz',0))<2800 and not a.xpath('./a:solidFill/a:srgbClr[@val="666F79"]'):bad.append((i+1,a.get('sz')))
 for s in l.shapes:
  if s.has_chart:
   charts+=1
   assert all(int(v)>=2800 for v in s.chart._chartSpace.xpath('.//a:defRPr/@sz|.//a:rPr/@sz'))
print('bad',bad[:12],len(bad),'charts',charts)
assert not bad and charts==4
assert ZipFile(f).testzip()==None
assert main.read_bytes()==b.read_bytes()
main.write_bytes(f.read_bytes())
assert main.read_bytes()==f.read_bytes()
print('verified')
