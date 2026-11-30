"""Interfaz Streamlit para CodeAudit AI 2.1."""
import json
from pathlib import Path
import streamlit as st
from codeaudit.engine import analyze, ollama_review, language_for

def build_pdf(report):
    """Genera un informe PDF en memoria. No ejecuta el código auditado."""
    from io import BytesIO
    from html import escape
    from datetime import datetime, timezone
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.8*cm, rightMargin=1.8*cm,
                            topMargin=1.7*cm, bottomMargin=1.7*cm,
                            title="CodeAudit AI - Informe de auditoría")
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="AuditTitle", parent=styles["Title"],
                              textColor=colors.HexColor("#16324F"), fontSize=17, leading=21))
    styles.add(ParagraphStyle(name="AuditHeading", parent=styles["Heading2"],
                              textColor=colors.HexColor("#16324F"), spaceBefore=12))
    def para(s, style="BodyText"):
        cleaned = "".join(c if ord(c) >= 32 or c in "\n\t" else " " for c in str(s))
        return Paragraph(escape(cleaned).replace("\n", "<br/>"), styles[style])

    origin = report.get("procedencia_ia") or {}
    prob = origin.get("probabilidad")
    probability = f"{prob}%" if prob is not None else "Indeterminada"
    errors = report.get("errores") or []
    practices = report.get("practicas") or []
    story = [
        para("CODEAUDIT AI - INFORME DE AUDITORÍA", "AuditTitle"),
        para("Archivo: " + str(report.get("archivo", "No especificado"))),
        para("Lenguaje: " + str(report.get("lenguaje", "No especificado"))),
        para("Fecha UTC: " + datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")),
        Spacer(1, 12),
        para("1. Resumen ejecutivo", "AuditHeading"),
    ]
    rows = [[para("Procedencia IA"), para("Errores"), para("Malas prácticas")],
            [para(probability), para(len(errors)), para(len(practices))]]
    table = Table(rows, colWidths=[5.5*cm, 5.5*cm, 5.5*cm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#E6EFF7")),
        ("BOX", (0,0), (-1,-1), .5, colors.HexColor("#D6E1EC")),
        ("INNERGRID", (0,0), (-1,-1), .3, colors.HexColor("#D6E1EC")),
        ("VALIGN", (0,0), (-1,-1), "TOP"), ("LEFTPADDING", (0,0), (-1,-1), 9),
        ("TOPPADDING", (0,0), (-1,-1), 9), ("BOTTOMPADDING", (0,0), (-1,-1), 9),
    ]))
    story += [table, Spacer(1, 9)]
    story += [para("2. Procedencia IA", "AuditHeading"),
              para("Estimación: " + probability),
              para("Estado: " + str(origin.get("estado", "No disponible")))]
    if origin.get("metodo"):
        story.append(para("Método: " + str(origin["metodo"])))
    for note in origin.get("indicios") or []:
        story.append(para("- " + str(note)))
    for section, title, issues in ((3, "Errores y diagnósticos", errors),
                                   (4, "Malas prácticas", practices)):
        story.append(para(f"{section}. {title} ({len(issues)})", "AuditHeading"))
        if not issues:
            story.append(para("No se reportaron hallazgos con los verificadores disponibles."))
        for i, item in enumerate(issues, 1):
            line = item.get("linea")
            header = f"{i}. {item.get('regla', 'Sin regla')} | Severidad: {item.get('severidad', 'N/D')}"
            if line:
                header += f" | Línea: {line}"
            story.append(para(header))
            for key, label in (("descripcion", "Descripción"), ("herramienta", "Herramienta"),
                               ("evidencia", "Evidencia"), ("correccion", "Corrección")):
                if item.get(key):
                    story.append(para(label + ": " + str(item[key])))
            story.append(Spacer(1, 7))
    story.append(para("5. Herramientas y observaciones", "AuditHeading"))
    story.append(para("; ".join(map(str, report.get("herramientas") or [])) or "Sin detalle"))
    for note in report.get("avisos") or []:
        story.append(para("Advertencia: " + str(note)))
    story.append(para("6. Conclusiones y limitaciones", "AuditHeading"))
    story.append(para("La ausencia de hallazgos no garantiza un programa libre de defectos. "
                      "La probabilidad de procedencia IA es experimental, depende del dataset "
                      "y no demuestra autoría individual. Se recomienda revisión humana y pruebas adicionales."))
    if report.get("revision_ia_local"):
        story.append(para("Anexo: interpretación con IA local", "AuditHeading"))
        story.append(para(str(report["revision_ia_local"])[:10000]))
    def page_number(canvas, doc):
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748B"))
        canvas.drawRightString(A4[0]-1.8*cm, 1.1*cm, f"Página {doc.page}")
    doc.build(story, onFirstPage=page_number, onLaterPages=page_number)
    return buf.getvalue()


st.set_page_config(page_title='CodeAudit AI 2.1',page_icon='🛡️',layout='wide')
st.title('🛡️ CodeAudit AI 2.1')
st.caption('Auditoría reproducible de código fuente | Procedencia IA · Errores · Malas prácticas')
st.info('No ejecuta el código enviado. Los hallazgos de analizadores y las hipótesis se identifican por separado. La probabilidad de procedencia requiere un modelo entrenado y evaluado.')
with st.sidebar:
    st.header('Configuración')
    dialect=st.selectbox('Dialecto SQL',['ansi','postgres','mysql','sqlite','tsql','bigquery','snowflake','oracle','spark3','duckdb'])
    enable_ollama=st.checkbox('Usar explicación de IA local (Ollama)',value=False,disabled=True,help='No disponible en esta versión en la nube; Ollama funciona solo en la laptop original.')
    model=st.text_input('Modelo Ollama','qwen2.5-coder:3b',disabled=not enable_ollama)
    use_classifier=st.checkbox('Usar clasificador experimental de procedencia',value=False)
    model_path=st.text_input('Ruta del modelo .joblib','modelos/procedencia.joblib',disabled=not use_classifier)
    st.caption('Carga únicamente el modelo .joblib entrenado por ti. No subas datasets ni código confidencial a esta app pública.')
    st.markdown('**Herramientas opcionales:** Ruff / PMD / SQLFluff.\n\n**Sin instalarlas:** algunas reglas internas y compilación con javac si está disponible.')
col1,col2=st.columns([1,1])
with col1:
    uploaded=st.file_uploader('Cargar archivo de código (.py, .java, .sql)',type=['py','java','sql'])
    examples={p.name:p for p in Path(__file__).parent.joinpath('ejemplos').glob('*') if p.suffix.lower() in ('.java','.py','.sql')}
    example_name=st.selectbox('O seleccionar ejemplo de demostración',['(escribir manualmente)']+sorted(examples))
    default_code=examples[example_name].read_text(encoding='utf-8') if example_name in examples else ''
    if uploaded is not None:
        name=uploaded.name
        try: default_code=uploaded.getvalue().decode('utf-8')
        except UnicodeDecodeError: st.error('El archivo debe estar en UTF-8.');st.stop()
    else:
        name=example_name if example_name in examples else 'ejemplo.py'
    filename=st.text_input('Nombre del archivo (extensión para identificar lenguaje)',value=name)
    source=st.text_area('Código fuente',value=default_code,height=350)
    st.caption('No se ejecuta directamente el código subido. Aplicación pública de demostración: no ingreses código institucional o confidencial.')
    go=st.button('🔎 Analizar código',type='primary',use_container_width=True)
with col2:
    if go:
        try:
            report=analyze(source,filename,dialect,str(Path(__file__).resolve().parent / model_path) if use_classifier else None)
            st.session_state['report']=report
            st.session_state['original']=source
            if enable_ollama:
                with st.spinner('Consultando el modelo local...'):
                    try: report['revision_ia_local']=ollama_review(source,report,model)
                    except Exception as e: report['avisos'].append('Ollama no está disponible: '+str(e)[:230])
        except Exception as e:
            st.error(str(e));st.stop()
    r=st.session_state.get('report')
    if r:
        st.subheader('Resultados de auditoría')
        st.caption(f"Archivo: {r['archivo']} · Lenguaje identificado: {r['lenguaje']}")
        m1,m2,m3=st.columns(3)
        o=r['procedencia_ia']
        m1.metric('Procedencia IA',f"{o['probabilidad']}%" if o['probabilidad'] is not None else 'Indeterminada')
        m2.metric('Errores / diagnósticos',len(r['errores']))
        m3.metric('Malas prácticas',len(r['practicas']))
        tabs=st.tabs(['🧠 Procedencia','🐞 Errores','🛡️ Buenas prácticas','📋 Informe'])
        with tabs[0]:
            st.write(o['estado'])
            for ind in o.get('indicios',[]):st.write('•',ind)
            if o.get('metricas_validacion'): st.json(o['metricas_validacion'])
        with tabs[1]:
            if r['errores']: st.dataframe(r['errores'],use_container_width=True,hide_index=True)
            else: st.success('No se reportaron errores con los comprobadores disponibles; no prueba ausencia total de errores.')
        with tabs[2]:
            if r['practicas']:st.dataframe(r['practicas'],use_container_width=True,hide_index=True)
            else:st.info('No se reportaron malas prácticas con las reglas disponibles.')
        with tabs[3]:
            st.subheader('Informe integral de auditoría')
            st.caption(f"Archivo: {r['archivo']} · Lenguaje: {r['lenguaje']}")
            st.markdown('#### 1. Resumen ejecutivo')
            a,b,c=st.columns(3)
            a.metric('Procedencia IA',f"{o['probabilidad']}%" if o['probabilidad'] is not None else 'Indeterminada')
            b.metric('Errores / diagnósticos',len(r['errores']))
            c.metric('Malas prácticas',len(r['practicas']))
            if r['errores'] or r['practicas']:
                st.warning(f"Se reportaron {len(r['errores'])} errores/diagnósticos y {len(r['practicas'])} malas prácticas para revisión.")
            else:
                st.success('No se reportaron hallazgos con los verificadores disponibles en esta ejecución.')
            st.markdown('#### 2. Procedencia IA')
            st.write('**Estado:**',o.get('estado','No disponible'))
            if o.get('metodo'): st.caption('Método: '+str(o['metodo']))
            for ind in o.get('indicios',[]): st.write('•',ind)
            st.caption('El porcentaje es experimental y no demuestra autoría individual.')
            for title, key, number in [('Errores y diagnósticos','errores',3),('Malas prácticas','practicas',4)]:
                issues=r.get(key) or []
                st.markdown(f'#### {number}. {title} ({len(issues)})')
                if not issues:
                    st.info('No se reportaron hallazgos con los verificadores disponibles.')
                else:
                    st.dataframe(issues,use_container_width=True,hide_index=True)
                    for i, issue in enumerate(issues,1):
                        line=issue.get('linea')
                        label=f"{i}. {issue.get('regla','Hallazgo')} · {issue.get('severidad','N/D')}"
                        if line: label+=f" · línea {line}"
                        with st.expander(label):
                            st.write('**Descripción:**',issue.get('descripcion','No disponible'))
                            st.write('**Herramienta:**',issue.get('herramienta','No especificada'))
                            if issue.get('evidencia'): st.code(str(issue['evidencia']),language='text')
                            st.write('**Corrección sugerida:**',issue.get('correccion','Revisión manual'))
            st.markdown('#### 5. Herramientas y observaciones')
            st.write('**Herramientas:** '+'; '.join(map(str,r.get('herramientas') or [])))
            for aviso in r.get('avisos') or []: st.warning(str(aviso))
            if r.get('revision_ia_local'):
                st.markdown('#### Interpretación complementaria con IA local')
                st.write(r['revision_ia_local'])
            st.markdown('#### 6. Conclusiones y límites')
            st.write('El informe documenta los resultados del motor de auditoría. Se recomienda revisar los hallazgos y ejecutar pruebas adicionales.')
            st.caption('Cero hallazgos no garantiza ausencia de defectos. La estimación IA no prueba autoría.')
            left,right=st.columns(2)
            with left:
                try:
                    pdf=build_pdf(r)
                    st.download_button('⬇ Descargar informe PDF',data=pdf,file_name='informe_codeaudit.pdf',mime='application/pdf',use_container_width=True)
                except Exception as e:
                    st.warning('PDF no disponible: '+str(e)[:150])
            with right:
                st.download_button('⬇ Descargar resultado JSON',data=json.dumps(r,indent=2,ensure_ascii=False),file_name='auditoria_codeaudit.json',mime='application/json',use_container_width=True)
    else:
        st.markdown('### ¿Qué analiza CodeAudit AI?')
        st.markdown('**1. Procedencia:** muestra límites y evidencia; porcentaje solo con clasificador entrenado.  \n**2. Errores:** usa AST Python / javac / SQLFluff.  \n**3. Malas prácticas:** Ruff, PMD, SQLFluff y heurísticas locales.')
        st.markdown('**Prueba recomendada:** selecciona `clientes_inseguro.py` y pulsa **Analizar código**.')
