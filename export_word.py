"""Export the existing measured OEL report to editable Word; no experiments rerun.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
Requires: python -m pip install python-docx
"""
from pathlib import Path
import re
from zipfile import ZipFile

from docx import Document
from docx.enum.section import WD_SECTION_START
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.shared import Inches, Mm, Pt, RGBColor

from delivery.grid import ROOT
from delivery.identity import STAMP


def add_inline(paragraph,text):
    """Keep compact reference labels clickable instead of displaying long URLs."""
    position=0
    for match in re.finditer(r'\[([^\]]+)\]\((https?://[^)]+)\)',text):
        paragraph.add_run(text[position:match.start()])
        label,url=match.groups()
        link=OxmlElement('w:hyperlink')
        link.set(qn('r:id'),paragraph.part.relate_to(url,RELATIONSHIP_TYPE.HYPERLINK,is_external=True))
        run=OxmlElement('w:r')
        properties=OxmlElement('w:rPr')
        size=OxmlElement('w:sz')
        size.set(qn('w:val'),'16')
        properties.append(size)
        run.append(properties)
        content=OxmlElement('w:t')
        content.text=label
        run.append(content)
        link.append(run)
        paragraph._p.append(link)
        position=match.end()
    paragraph.add_run(text[position:])


def export_word(source=None, destination=None):
    source=Path(source or ROOT/'outputs/report/oel_report.md')
    destination=Path(destination or source.with_suffix('.docx'))
    doc=Document()
    section=doc.sections[0]
    section.page_width,section.page_height=Mm(210),Mm(297)
    section.top_margin=Mm(19)
    section.bottom_margin=Mm(25)
    section.left_margin=Mm(16)
    section.right_margin=Mm(16)
    normal=doc.styles['Normal']
    normal.font.name='Times New Roman'
    normal.font.size=Pt(10)
    normal.paragraph_format.space_after=Pt(4)
    normal.paragraph_format.line_spacing=1
    normal.paragraph_format.widow_control=True
    for name in ('Heading 1','Heading 2'):
        style=doc.styles[name]
        style.font.name='Times New Roman'
        style.font.size=Pt(10)
        style.font.bold=True
        style.font.color.rgb=RGBColor(0,0,0)
        style.paragraph_format.space_before=Pt(8)
        style.paragraph_format.space_after=Pt(4)
    doc.core_properties.title='Autonomous Delivery Agent: Modelling, Search and Experiments'
    doc.core_properties.author=STAMP
    doc.core_properties.subject='CS-370 OEL | Instance 230e1f32 | '+STAMP
    footer=section.footer.paragraphs[0]
    footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
    field=OxmlElement('w:fldSimple')
    field.set(qn('w:instr'),'PAGE')
    footer._p.append(field)

    lines=source.read_text(encoding='utf-8').splitlines()
    title=doc.add_paragraph(lines[0].removeprefix('# '))
    title.alignment=WD_ALIGN_PARAGRAPH.CENTER
    title.runs[0].font.size=Pt(24)
    authors=doc.add_paragraph(STAMP)
    authors.alignment=WD_ALIGN_PARAGRAPH.CENTER
    authors.runs[0].font.size=Pt(8)
    subtitle=doc.add_paragraph('CS-370 Artificial Intelligence | OEL | Instance 230e1f32')
    subtitle.alignment=WD_ALIGN_PARAGRAPH.CENTER
    subtitle.runs[0].font.size=Pt(8)
    body=doc.add_section(WD_SECTION_START.CONTINUOUS)
    columns=body._sectPr.find(qn('w:cols'))
    columns.set(qn('w:num'),'2')
    columns.set(qn('w:space'),'238')

    i=1
    skipped_author=False
    table_count=image_count=0
    while i<len(lines):
        line=lines[i].strip()
        i+=1
        if not line:
            continue
        if line==STAMP and not skipped_author:
            skipped_author=True
            continue
        if line.startswith('## '):
            heading=line[3:]
            p=doc.add_paragraph(heading,style='Heading 1')
            if re.match(r'^[IVX]+\. ',heading) or heading=='References':
                p.alignment=WD_ALIGN_PARAGRAPH.CENTER
                p.text=heading.upper()
                for run in p.runs:
                    run.bold=False
            elif re.match(r'^[A-C]\. ',heading):
                for run in p.runs:
                    run.bold=False
                    run.italic=True
        elif line.startswith('!['):
            match=re.fullmatch(r'!\[(.*?)\]\((.*?)\)',line)
            if not match:
                raise ValueError(f'Unsupported figure reference: {line}')
            caption,image=match.groups()
            p=doc.add_paragraph()
            p.alignment=WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next=True
            p.add_run().add_picture(str((source.parent/image).resolve()),width=Inches(3.23))
            p=doc.add_paragraph(caption)
            p.paragraph_format.keep_with_next=True
            for run in p.runs:
                run.font.size=Pt(8)
            image_count+=1
        elif line.startswith('|'):
            rows=[line]
            while i<len(lines) and lines[i].strip().startswith('|'):
                rows.append(lines[i].strip())
                i+=1
            rows=[r for r in rows if not re.fullmatch(r'[|\s:\-]+',r)]
            cells=[[s.strip().replace(r'\|','|') for s in re.split(r'(?<!\\)\|',row.strip('|'))] for row in rows]
            table=doc.add_table(rows=0,cols=len(cells[0]))
            table.style='Table Grid'
            table.autofit=False
            for column in table.columns:
                column.width=Inches(3.23/len(cells[0]))
            for index,row in enumerate(cells):
                target=table.add_row().cells
                if row[0]==STAMP:
                    cell=target[0].merge(target[-1])
                    cell.text=STAMP
                    for run in cell.paragraphs[0].runs:
                        run.font.size=Pt(6)
                    continue
                for cell,text in zip(target,row):
                    cell.text=text
                    for paragraph in cell.paragraphs:
                        paragraph.paragraph_format.space_after=Pt(2)
                        for run in paragraph.runs:
                            run.font.size=Pt(8)
                            run.bold=index==0
                    if index==0:
                        shading=OxmlElement('w:shd')
                        shading.set(qn('w:fill'),'DFEBF0')
                        cell._tc.get_or_add_tcPr().append(shading)
                if index==0:
                    repeat=OxmlElement('w:tblHeader')
                    table.rows[-1]._tr.get_or_add_trPr().append(repeat)
            table_count+=1
        else:
            p=doc.add_paragraph()
            add_inline(p,line)
            if line==STAMP:
                for run in p.runs:
                    run.font.size=Pt(6)
            elif line.startswith('TABLE '):
                p.paragraph_format.keep_with_next=True
                for run in p.runs:
                    run.font.size=Pt(8)
            elif re.match(r'^\[\d+\] ',line):
                p.paragraph_format.left_indent=Pt(10)
                p.paragraph_format.first_line_indent=Pt(-10)
                for run in p.runs:
                    run.font.size=Pt(8)
            else:
                p.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
    destination.parent.mkdir(parents=True,exist_ok=True)
    doc.save(destination)
    reopened=Document(destination)
    text='\n'.join(p.text for p in reopened.paragraphs)
    if len(reopened.tables)!=7 or len(reopened.inline_shapes)!=7:
        raise AssertionError('Word conversion lost tables or figures')
    for required in ('PEAS','Admissibility proof','Consistency proof','26.67%','REFERENCES',STAMP):
        if required not in text:
            raise AssertionError(f'Missing report content: {required}')
    with ZipFile(destination) as package:
        if package.testzip() is not None:
            raise AssertionError('Invalid DOCX archive')
    return destination,table_count,image_count


if __name__=='__main__':
    print(STAMP)
    path,tables,images=export_word()
    print(f'Created {path}: {tables} editable tables and {images} embedded figures.')
