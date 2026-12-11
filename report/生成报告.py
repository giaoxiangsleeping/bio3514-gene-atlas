from pathlib import Path
from xml.sax.saxutils import escape
import re
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle, Flowable, KeepTogether

root = Path(__file__).resolve().parent
pdfmetrics.registerFont(TTFont('CN', r'C:\Windows\Fonts\msyh.ttc'))
pdfmetrics.registerFont(TTFont('CNBold', r'C:\Windows\Fonts\msyhbd.ttc'))
pdfmetrics.registerFontFamily('CN', normal='CN', bold='CNBold', italic='CN', boldItalic='CNBold')
ink=colors.HexColor('#183e3a'); accent=colors.HexColor('#137366'); pale=colors.HexColor('#eaf4f0'); slate=colors.HexColor('#425851')
styles={
 'cover':ParagraphStyle('cover',fontName='CNBold',fontSize=19,leading=31,textColor=ink,alignment=TA_CENTER,spaceAfter=16,wordWrap='CJK'),
 'subtitle':ParagraphStyle('subtitle',fontName='CNBold',fontSize=13,leading=22,textColor=accent,alignment=TA_CENTER,spaceAfter=25,wordWrap='CJK'),
 'h1':ParagraphStyle('h1',fontName='CNBold',fontSize=15,leading=22,textColor=ink,spaceBefore=4,spaceAfter=12,keepWithNext=True,wordWrap='CJK'),
 'h2':ParagraphStyle('h2',fontName='CNBold',fontSize=11,leading=17,textColor=accent,spaceBefore=7,spaceAfter=5,keepWithNext=True,wordWrap='CJK'),
 'body':ParagraphStyle('body',fontName='CN',fontSize=10.2,leading=18,textColor=colors.HexColor('#202e2b'),spaceAfter=7,wordWrap='CJK',allowWidows=0,allowOrphans=0),
 'cell':ParagraphStyle('cell',fontName='CN',fontSize=8.8,leading=14,textColor=colors.HexColor('#233d36'),wordWrap='CJK'),
 'cellhead':ParagraphStyle('cellhead',fontName='CNBold',fontSize=8.8,leading=14,textColor=ink,wordWrap='CJK'),
}

def markup(s):
 s=escape(s)
 s=re.sub(r'\*\*(.+?)\*\*',r'<b>\1</b>',s)
 return s

class SchemaDiagram(Flowable):
 def __init__(self,kind):
  Flowable.__init__(self); self.kind=kind; self.width=475; self.height=165 if kind=='ER' else 90
 def box(self,x,y,w,h,title,detail=''):
  c=self.canv;c.setFillColor(pale);c.setStrokeColor(colors.HexColor('#98c8b5'));c.roundRect(x,y,w,h,5,fill=1,stroke=1)
  c.setFont('CNBold',8.5);c.setFillColor(ink);c.drawCentredString(x+w/2,y+h-13,title)
  if detail: c.setFont('CN',7);c.setFillColor(slate);c.drawCentredString(x+w/2,y+7,detail)
 def line(self,x1,y1,x2,y2,lab=''):
  c=self.canv;c.setStrokeColor(accent);c.setLineWidth(.8);c.line(x1,y1,x2,y2)
  if lab: c.setFont('CN',7);c.setFillColor(accent);c.drawCentredString((x1+x2)/2,(y1+y2)/2+3,lab)
 def draw(self):
  if self.kind=='ER':
   self.box(5,112,85,32,'species','物种');self.box(120,112,85,32,'gene','基因');self.box(250,112,95,32,'protein','蛋白质');self.box(380,112,90,32,'GO term','术语及版本')
   self.line(90,128,120,128,'1:N');self.line(205,128,250,128,'M:N');self.line(345,128,380,128,'M:N')
   self.box(122,54,103,30,'gene_protein','批次内映射');self.box(268,54,102,30,'annotation','注释与证据')
   self.line(173,112,173,84);self.line(300,112,300,84)
   self.box(5,4,105,30,'import_batch','数据来源与批次');self.box(147,4,105,30,'gene_set','候选集合');self.box(291,4,145,30,'gene_set_member','集合—基因关系')
   self.line(57,34,57,69);self.line(57,69,122,69);self.line(252,19,291,19)
  else:
   self.box(0,28,100,40,'React','浏览器页面');self.box(125,28,100,40,'Nginx','静态文件与代理');self.box(250,28,105,40,'Gunicorn / Flask','参数、权限、业务');self.box(380,28,95,40,'PostgreSQL','数据、约束、事务')
   self.line(100,48,125,48,'HTTP');self.line(225,48,250,48,'API');self.line(355,48,380,48,'SQL')

def footer(canvas,doc):
 w,h=A4; canvas.saveState();canvas.setStrokeColor(colors.HexColor('#dceae4'));canvas.line(56,45,w-56,45);canvas.setFont('CN',8);canvas.setFillColor(colors.HexColor('#6b8078'));canvas.drawString(56,31,'BIO3514  |  Gene Atlas  |  高翔');canvas.drawRightString(w-56,31,str(doc.page));canvas.restoreState()

lines=(root/'BIO3514项目报告_高翔.md').read_text(encoding='utf-8-sig').splitlines()
blocks=[];i=0;cover=True
while i<len(lines):
 line=lines[i].strip();i+=1
 if not line: continue
 if line=='---PAGE---': blocks.append(PageBreak());cover=False;continue
 if line in ('[[ER]]','[[ARCH]]'): blocks.append(SchemaDiagram('ER' if line=='[[ER]]' else 'ARCH'));blocks.append(Spacer(1,5));continue
 if line.startswith('|'):
  rows=[line]
  while i<len(lines) and lines[i].strip().startswith('|'): rows.append(lines[i].strip());i+=1
  data=[[Paragraph(markup(c.strip()),styles['cellhead' if ri==0 else 'cell']) for c in row.strip('|').split('|')] for ri,row in enumerate(rows)]
  n=len(data[0]); widths=([135,190,140] if n==3 else [255,210])
  table=Table(data,colWidths=widths,repeatRows=1,hAlign='LEFT');table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),pale),('GRID',(0,0),(-1,-1),.35,colors.HexColor('#cbded4')),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4)]));blocks.extend([table,Spacer(1,6)]);continue
 if line.startswith('# '): style='cover' if cover else 'h1';line=line[2:]
 elif line.startswith('## '): style='subtitle' if cover and 'Gene Atlas' in line else 'h2';line=line[3:]
 else: style='body'
 blocks.append(Paragraph(markup(line),styles[style]))
output=root/'BIO3514项目报告_高翔.pdf'
SimpleDocTemplate(str(output),pagesize=A4,leftMargin=65,rightMargin=65,topMargin=55,bottomMargin=60,title='BIO3514 Gene Atlas 课程项目报告',author='高翔').build(blocks,onFirstPage=footer,onLaterPages=footer)
print('Created',output)
