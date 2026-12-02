"""Build the editable delta from observed execution metadata."""
from pathlib import Path
import json
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
root=Path(__file__).resolve().parents[2]
runs={p.parent.name:json.loads(p.read_text()) for p in sorted((root/'evidence').glob('smoke-*/result.json'))}
doc=Document(); sec=doc.sections[0]
sec.page_height=Cm(29.7);sec.page_width=Cm(21)
sec.top_margin=Cm(1.8);sec.bottom_margin=Cm(1.6);sec.left_margin=sec.right_margin=Cm(2)
for name in ['Normal','Title','Subtitle','Heading 1','Heading 2']:
 st=doc.styles[name];st.font.name='DejaVu Sans';st.font.color.rgb=RGBColor(0,0,0)
 st.paragraph_format.space_after=Pt(6)
doc.styles['Normal'].font.size=Pt(10)
doc.styles['Normal'].paragraph_format.line_spacing=1.1
doc.styles['Title'].font.size=Pt(22)
# Remove inherited template decorations and theme colors.
for style in doc.styles:
 for border in list(style.element.iter(qn('w:pBdr'))): border.getparent().remove(border)
 if style.type==1: style.font.color.rgb=RGBColor(0,0,0)
doc.styles['Heading 1'].font.size=Pt(13)
foot=sec.footer.paragraphs[0];foot.alignment=2
foot.add_run('Igor Bispo | PGENE601/PPGINF554 | ')
fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');foot._p.append(fld)
doc.add_paragraph('Primeiro delta do CEG4N',style='Title')
doc.add_paragraph('Igor Bispo · PGENE601/PPGINF554 · 18 de outubro de 2026',style='Subtitle')
doc.add_paragraph((root/'results/conclusao-delta.txt').read_text().strip())
doc.add_heading('Ambiente e código utilizados',1)
doc.add_paragraph('Fedora Linux 44, x86_64, 7,4 GiB de RAM. Python global 3.14.8 preservado; CPython 3.9.25 em ambiente virtual local, com uv 0.13.1. PyTorch 1.11.0+cpu, torchvision 0.12.0, NumPy 1.23.2, ONNX 1.12.0 e ONNX Runtime 1.12.1. ESBMC 8.5.0 está instalado. As demais versões constam no arquivo de dependências fixadas.')
doc.add_paragraph('A proposta local adota Matos Jr. et al., IEEE TCAD 43(4), 2024, DOI 10.1109/TCAD.2023.3335313. A seção V-B4 do artigo aponta para o Zenodo 7126601. Usei o ZIP v2 de 29/09/2022, com MD5 conferido. O depósito anterior ao artigo não deve ser tratado como comprovação de todas as extensões de 2024.')
doc.add_paragraph('SHA256 do ZIP: '+json.loads((root/'evidence/artifact.json').read_text())['sha256'])
doc.add_paragraph('O ZIP não contém histórico Git: commit dos autores [preencher]. Os cinco PDFs originais foram preservados e seus hashes registrados. Não foi encontrado AGENTS.md aplicável.')
doc.add_heading('Teste executado',1)
doc.add_paragraph('Usei iris_3x2, o menor modelo Iris fornecido, com raio 0.01 e top-1. Testei as três propriedades fornecidas e uma configuração mínima restrita à primeira, com semente 7777 e limite externo de 180 s. O harness chama a API nativa com objetivo single, NSGAII e estratégia DONT. Nesse modo, o código usa população 1 e 20 avaliações e repete a precisão entre camadas. A CLI original fixa GPFQ e foi registrada separadamente.')
table=doc.add_table(rows=1,cols=4);table.autofit=False
widths=[7.4,4.1,2.5,1.5]
for col,width in zip(table.columns,widths): col.width=Cm(width)
for cell,text,width in zip(table.rows[0].cells,['Execução','Estado','Tempo','Saída'],[7,5,2,1.5]):
 cell.text=text;cell.width=Cm(width)
for key,r in runs.items():
 if key in ['smoke-esbmc-initial','smoke-esbmc']: continue
 row=table.add_row().cells
 name={'smoke-esbmc-elf-fixed':'CLI original GPFQ','smoke-api-esbmc':'API ESBMC 3 propriedades','smoke-api-nnequiv':'API NNEquiv 3 propriedades','smoke-api-nnequiv-one-property':'API NNEquiv 1 propriedade'}[key]
 for c,t in zip(row,[name,r['status'].replace('interrompida_por_limite_de_tempo','limite externo'),f"{r['duration_seconds']:.2f} s",str(r['exit_code'])]):c.text=t
for ri,row in enumerate(table.rows):
 for cell in row.cells:
  tcpr=cell._tc.get_or_add_tcPr();borders=OxmlElement('w:tcBorders')
  for side in ['top','left','bottom','right']:
   el=OxmlElement('w:'+side);el.set(qn('w:val'),'single');el.set(qn('w:sz'),'4');el.set(qn('w:color'),'D9D9D9');borders.append(el)
  tcpr.append(borders)
  if ri==0:
   sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'E8EDF2');tcpr.append(sh)
  for p in cell.paragraphs:
   p.paragraph_format.space_after=Pt(4);p.paragraph_format.space_before=Pt(4)
   for run in p.runs:run.font.size=Pt(8)
doc.add_page_break()
doc.add_heading('Resultado e limitações',1)
for para in (root/'results/resultados-delta.txt').read_text().strip().split('\n\n'):doc.add_paragraph(para)
doc.add_heading('Reprodução e evidências',1)
doc.add_paragraph('Instruções completas: docs/reproducao.md. Preparação: bash scripts/bootstrap.sh, com uv 0.13.1 disponível. Execução: .venv/bin/python scripts/run_smoke.py --verifier NNEQUIV --property-id 1.01 --label nova-execucao --timeout 180. Trocar NNEQUIV por ESBMC para a tentativa correspondente. Cada label deve ser inédita.')
doc.add_paragraph('Os diretórios evidence/smoke-* contêm logs integrais, comandos, configurações, tempos e códigos de saída observados. O wrapper distingue falha de interrupção externa por tempo, que recebe código 124. A lista de dependências, metadados do Zenodo, hashes do código e ajustes ELF também foram versionados.')
doc.add_paragraph('Não houve acesso à tela do terminal. Nenhuma imagem de terminal foi produzida. O script seminar/tools/capture-terminal.sh exibe os registros para uma captura manual real; arquivo da captura [preencher]. A captura abaixo registra somente o repositório privado criado pelo usuário.')
doc.add_picture(str(root/'evidence/github-private.jpg'),width=Cm(10.5))
doc.add_paragraph('Captura real do GitHub no navegador. Não é evidência de execução do CEG4N.',style='Caption')
doc.add_paragraph('Fontes: documentos locais da proposta e do artigo; https://zenodo.org/records/7126601. Sem submissão ao Google Sala de Aula.')
(root/'seminar/docx').mkdir(parents=True,exist_ok=True)
doc.save(root/'seminar/docx/delta-01-ceg4n.docx')
