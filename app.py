"""Interfaz Streamlit para CodeAudit AI 2.1."""
import json
from pathlib import Path
import streamlit as st
from codeaudit.engine import analyze, ollama_review, language_for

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
            st.markdown('**Herramientas:** '+', '.join(r['herramientas']))
            if r['avisos']:
                for a in r['avisos']:st.warning(a)
            if r.get('revision_ia_local'):st.markdown('### Interpretación con IA local');st.write(r['revision_ia_local'])
            st.download_button('⬇ Descargar resultado JSON',data=json.dumps(r,indent=2,ensure_ascii=False),file_name='auditoria_codeaudit.json',mime='application/json',use_container_width=True)
    else:
        st.markdown('### ¿Qué analiza CodeAudit AI?')
        st.markdown('**1. Procedencia:** muestra límites y evidencia; porcentaje solo con clasificador entrenado.  \n**2. Errores:** usa AST Python / javac / SQLFluff.  \n**3. Malas prácticas:** Ruff, PMD, SQLFluff y heurísticas locales.')
        st.markdown('**Prueba recomendada:** selecciona `clientes_inseguro.py` y pulsa **Analizar código**.')
