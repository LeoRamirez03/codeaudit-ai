# CodeAudit AI 2.1 — Publicación en Streamlit Community Cloud

## Antes de subir a GitHub

1. Descomprime `CodeAudit_AI_Cloud_Lista_Para_GitHub.zip`.
2. De tu proyecto local, copia `modelos/procedencia.joblib` a la carpeta `modelos/` de este proyecto preparado. Este modelo fue entrenado y evaluado previamente; **no viene en el ZIP**.
3. Verifica que `app.py`, `requirements.txt`, `packages.txt` y `modelos/` estén en el mismo nivel.
4. Nunca subas `.venv`, `datos/`, CSV de entrenamiento, archivos confidenciales ni claves.

## GitHub

1. Abre https://github.com/new y crea un repositorio `codeaudit-ai` (puede ser público para la demostración).
2. Ve al repositorio y elige `Add file` > `Upload files`.
3. Arrastra **el contenido de la carpeta descomprimida**, no el ZIP. Verifica que se mantengan los subdirectorios `codeaudit/`, `ejemplos/` y `modelos/`.
4. Comprueba que `modelos/procedencia.joblib` esté realmente en GitHub.
5. Confirma los archivos (Commit changes).

## Streamlit Community Cloud

1. Entra a https://share.streamlit.io y vincula tu cuenta GitHub.
2. `Create app` > `Yup, I have an app`.
3. Selecciona el repositorio `codeaudit-ai` y la rama `main`. Entrada: `app.py`.
4. Selecciona una URL disponible y despliega.
5. Abre la URL HTTPS y prueba Python, Java y SQL; activa el clasificador de procedencia.

## Dependencias

- `requirements.txt` instala Streamlit, Ruff, SQLFluff, joblib y la versión `scikit-learn==1.9.1`, igual a la utilizada para entrenar el modelo según la evidencia local.
- `packages.txt` solicita un JDK en Linux para disponer de `javac` (no instala PMD).
- Ollama local **no está disponible en la nube**. La opción se muestra desactivada intencionalmente. Los tres módulos principales funcionan sin Ollama una vez desplegado el modelo de procedencia.

## Riesgos/limitaciones

La predicción de procedencia es experimental y depende de las características del dataset. No prueba autoría humana ni IA. Para la demo publica usa solo código ficticio o autorizado. Evita pruebas simultáneas excesivas.

