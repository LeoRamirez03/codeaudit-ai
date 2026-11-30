"""Procedencia de código: entrenamiento verificable, sin atribuciones concluyentes.

Separación por problema/proyecto en tres conjuntos DISJUNTOS:
entrenamiento de clasificador, calibración de probabilidades y prueba final.
Nunca se ejecuta el código fuente del dataset.
"""
from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

LANGUAGES = ('Java', 'Python', 'SQL')
REQUIRED = {'code', 'origin', 'language', 'source_id'}


def _read_rows(csv_path: str) -> list[dict]:
    csv.field_size_limit(10_000_000)
    path = Path(csv_path)
    if not path.is_file():
        raise ValueError(f'No se encontró el dataset: {path}')
    with path.open('r', encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        columns = set(reader.fieldnames or [])
        missing = REQUIRED - columns
        if missing:
            raise ValueError('Faltan columnas: ' + ', '.join(sorted(missing)))
        rows = []
        for i, item in enumerate(reader, start=2):
            code = (item.get('code') or '').strip()
            origin = (item.get('origin') or '').strip().lower()
            language = (item.get('language') or '').strip().title()
            source_id = (item.get('source_id') or '').strip()
            if not code or not origin or not language or not source_id:
                continue
            if origin not in ('human', 'ai', 'mixed', 'unknown'):
                raise ValueError(f'Fila {i}: origin debe ser human, ai, mixed o unknown.')
            if language not in LANGUAGES:
                raise ValueError(f'Fila {i}: lenguaje no admitido: {language}.')
            rows.append({'code': code, 'origin': origin, 'language': language,
                         'source_id': source_id, 'fila': i,
                         'hash': hashlib.sha256(code.encode('utf-8')).hexdigest()})
        return rows


def check_dataset(csv_path: str) -> tuple[dict, list[dict]]:
    rows = _read_rows(csv_path)
    if not rows:
        raise ValueError('CSV sin muestras válidas. No se puede entrenar.')
    hashes = defaultdict(set)
    for r in rows:
        hashes[r['hash']].add(r['origin'])
    conflicts = [h for h, classes in hashes.items() if 'human' in classes and 'ai' in classes]
    if conflicts:
        raise ValueError(f'Hay {len(conflicts)} códigos idénticos etiquetados como human y ai. Revisa la procedencia.')
    seen = set()
    unique = []
    for r in rows:
        if r['hash'] in seen:
            continue
        seen.add(r['hash'])
        unique.append(r)
    classified = [r for r in unique if r['origin'] in ('human', 'ai')]
    counts = Counter((r['language'], r['origin']) for r in classified)
    sources = {f'{language}_{origin}':len({r['source_id'] for r in classified if r['language']==language and r['origin']==origin})
               for language in LANGUAGES for origin in ('human', 'ai')}
    eligible = []
    blockers = {}
    for language in LANGUAGES:
        ai = counts[language, 'ai']
        human = counts[language, 'human']
        reasons = []
        if min(ai, human) < 80:
            reasons.append(f'Se requieren >=80 códigos únicos por clase (human={human}, ai={ai}).')
        for cls in ('human', 'ai'):
            if sources[f'{language}_{cls}'] < 8:
                reasons.append(f'Se requieren >=8 grupos/ejercicios con etiqueta {cls}.')
        if reasons:
            blockers[language] = reasons
        else:
            eligible.append(language)
    report = {
        'total_filas_validas': len(rows),
        'codigos_unicos': len(unique),
        'duplicados_eliminados': len(rows)-len(unique),
        'no_binarios_excluidos': len(unique)-len(classified),
        'conteos': {language: {origin:counts[language,origin] for origin in ('human','ai')} for language in LANGUAGES},
        'grupos_por_clase': sources,
        'lenguajes_elegibles_por_conteos': eligible,
        'motivos_no_elegibilidad': blockers,
        'advertencia': 'Las etiquetas son las del dataset y requieren evidencia de procedencia externa; las cantidades no prueban fiabilidad.'
    }
    return report, classified


def _group_split(rows: list[dict], test_fraction: float, seed: int, min_per_class: int):
    from sklearn.model_selection import GroupShuffleSplit
    import numpy as np
    groups = np.array([r['source_id'] for r in rows], dtype=object)
    y = np.array([int(r['origin']=='ai') for r in rows], dtype=int)
    splitter = GroupShuffleSplit(n_splits=120, test_size=test_fraction, random_state=seed)
    for i_train, i_test in splitter.split(np.zeros(len(rows)), y, groups):
        n_a, n_h = int(y[i_test].sum()), int(len(i_test) - y[i_test].sum())
        tr_a, tr_h = int(y[i_train].sum()), int(len(i_train) - y[i_train].sum())
        if min(n_a,n_h) >= min_per_class and min(tr_a,tr_h) >= max(30, min_per_class):
            return [rows[i] for i in i_train], [rows[i] for i in i_test]
    raise ValueError('No fue posible crear conjuntos independientes y balanceados por source_id. Añade más problemas/fuentes por clase.')


def train_dataset(csv_path: str, destination: str) -> dict:
    import joblib
    import numpy as np
    import sklearn
    from sklearn.pipeline import make_pipeline
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import (accuracy_score, balanced_accuracy_score,
        precision_score, recall_score, f1_score, brier_score_loss, roc_auc_score,
        confusion_matrix)

    quality, rows = check_dataset(csv_path)
    eligible = quality['lenguajes_elegibles_por_conteos']
    if not eligible:
        raise ValueError('No se puede entrenar aún.\n' + json.dumps(quality['motivos_no_elegibilidad'], ensure_ascii=False, indent=2))
    models = {}
    metrics = {}
    for language in eligible:
        subset = [r for r in rows if r['language'] == language]
        # Particionar por PROBLEMA, no por clase: el mismo ejercicio puede tener
        # una solución humana y una de IA. Deben quedar en el mismo split.
        development, test = _group_split(subset, .20, 42, 10)
        train, calibrate = _group_split(development, .20, 43, 8)
        train_sources = {r['source_id'] for r in train}
        cal_sources = {r['source_id'] for r in calibrate}
        test_sources = {r['source_id'] for r in test}
        if train_sources & cal_sources or train_sources & test_sources or cal_sources & test_sources:
            raise AssertionError('Fuga de datos: source_id compartidos entre particiones.')
        if min(Counter(r['origin'] for r in train).values()) < 30:
            raise ValueError(f'{language}: datos insuficientes tras separar por grupos.')
        # El clasificador SOLO ve el conjunto train.
        base = make_pipeline(
            TfidfVectorizer(analyzer='char', ngram_range=(3,4), min_df=2, max_features=20000,
                            sublinear_tf=True),
            LogisticRegression(max_iter=1000, class_weight='balanced', random_state=42)
        )
        clip = lambda rs: [r['code'][:6000] for r in rs]
        yi = lambda rs: np.array([1 if r['origin']=='ai' else 0 for r in rs])
        base.fit(clip(train), yi(train))
        # La calibración aprende solo de un conjunto de fuentes DISJUNTO.
        # En vez de CV aleatoria se usa sigmoid de Platt sobre decision_function.
        cal_scores = base.decision_function(clip(calibrate)).reshape(-1,1)
        sigmoid = LogisticRegression(max_iter=1000, C=10000, random_state=42)
        sigmoid.fit(cal_scores, yi(calibrate))
        if sigmoid.coef_[0][0] <= 0:
            raise ValueError(f'{language}: la calibración produce un ajuste no monotónico. Revisa la calidad de datos.')
        y_test = yi(test)
        p = sigmoid.predict_proba(base.decision_function(clip(test)).reshape(-1,1))[:,1]
        pred = (p >= .5).astype(int)
        met = {
            'train_n':len(train), 'calibration_n':len(calibrate),'test_n':len(test),
            'train_groups':len(train_sources),'calibration_groups':len(cal_sources),'test_groups':len(test_sources),
            'test_ai':int(y_test.sum()),'test_human':int(len(y_test)-y_test.sum()),
            'accuracy':round(float(accuracy_score(y_test,pred)),4),
            'balanced_accuracy':round(float(balanced_accuracy_score(y_test,pred)),4),
            'precision_ai':round(float(precision_score(y_test,pred,zero_division=0)),4),
            'recall_ai':round(float(recall_score(y_test,pred,zero_division=0)),4),
            'f1_ai':round(float(f1_score(y_test,pred,zero_division=0)),4),
            'brier':round(float(brier_score_loss(y_test,p)),4),
            'roc_auc':round(float(roc_auc_score(y_test,p)),4),
            'confusion_matrix_human_ai':confusion_matrix(y_test,pred,labels=[0,1]).tolist(),
            'solapamiento_de_grupos':0,
            'protocolo':'train/cal/test separados por source_id; métricas solo en test independiente'
        }
        models[language] = {'base':base,'sigmoid':sigmoid}
        metrics[language] = met
    manifest = {
        'fecha_utc':datetime.now(timezone.utc).isoformat(),
        'datos':str(Path(csv_path).name), 'sha256_dataset':hashlib.sha256(Path(csv_path).read_bytes()).hexdigest(),
        'lenguajes':sorted(eligible),
        'metodo':'TF-IDF caracteres 3-4 + regresión logística + Platt en conjunto independiente',
        'version_sklearn':sklearn.__version__,
        'advertencia':'Estimación experimental dependiente del dataset; no prueba autoría. No aplicar para sanciones o acusaciones.',
        'limitaciones':'Las clases human/ai no cubren código mixto; dominio, modelo generador y tasa de IA en producción pueden diferir.',
        'metricas':metrics,
        'control_calidad':quality,
    }
    path = Path(destination)
    path.parent.mkdir(parents=True,exist_ok=True)
    joblib.dump({'models':models,'manifest':manifest},path)
    (path.parent/(path.stem+'_evaluacion.json')).write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    return manifest


def predict_origin(code: str, language: str, model_path: str) -> dict:
    import joblib
    # ¡ATENCIÓN! joblib es pickle: CARGAR EXCLUSIVAMENTE MODELOS PROPIOS.
    payload = joblib.load(model_path)
    if language not in payload['models']:
        return {'estado':'Sin modelo para este lenguaje','probabilidad':None,
                'indicios':['Este lenguaje no cuenta con un clasificador entrenado y evaluado.'],
                'metodo':'No disponible'}
    if len(code.strip()) < 80:
        return {'estado':'Muestra demasiado corta para estimar procedencia','probabilidad':None,
                'indicios':['Fragmento de menos de 80 caracteres: estimación no mostrada.'],
                'metodo':'Clasificador no aplicado'}
    m = payload['models'][language]
    score = m['base'].decision_function([code[:6000]]).reshape(-1,1)
    p = float(m['sigmoid'].predict_proba(score)[0,1])
    manifest = payload['manifest']
    return {'estado':'Estimación experimental, NO demuestra la autoría',
            'probabilidad':round(p*100,1),
            'indicios':['Comparación con patrones estadísticos del dataset usado para entrenamiento.',
                        'Puede fallar ante código mixto, modificaciones, generadores nuevos o proyectos distintos.'],
            'metodo':manifest['metodo'], 'metricas_validacion':manifest['metricas'][language]}
