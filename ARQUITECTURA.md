# Arquitectura del Sistema ETL - Comunidades Energéticas

## Tabla de Contenidos
1. [Visión General](#visión-general)
2. [Arquitectura del Sistema](#arquitectura-del-sistema)
3. [Componentes de Infraestructura](#componentes-de-infraestructura)
4. [Flujo de Datos](#flujo-de-datos)
5. [Procesos de la Función Lambda](#procesos-de-la-función-lambda)
6. [Pipeline de Transformación](#pipeline-de-transformación)
7. [Seguridad y Permisos](#seguridad-y-permisos)
8. [Monitoreo y Logs](#monitoreo-y-logs)

---

## Visión General

Este sistema implementa un pipeline ETL (Extract, Transform, Load) serverless en AWS que extrae datos de Google Sheets, los transforma y normaliza, y finalmente los carga en formato CSV a Amazon S3 para su consumo por Power BI.

### Características Principales
- **Serverless**: No requiere gestión de servidores
- **Automatizado**: Ejecución programada semanal
- **Escalable**: Maneja volúmenes variables de datos
- **Seguro**: Credenciales almacenadas en AWS Secrets Manager
- **Versionado**: Datos versionados en S3

---

## Arquitectura del Sistema

```
┌─────────────────────────────────────────────────────────────────────┐
│                          ARQUITECTURA ETL                           │
└─────────────────────────────────────────────────────────────────────┘

┌──────────────────┐
│  Google Sheets   │
│                  │
│  Datos de        │
│  Comunidades     │
│  Energéticas     │
└────────┬─────────┘
         │
         │ 1. Extract
         │ (Google Sheets API)
         ▼
┌──────────────────────────────────────────────────────────────┐
│                     AWS Lambda Function                      │
│                  comunidades-energeticas-etl                 │
│                                                              │
│  ┌─────────────┐  ┌──────────────┐  ┌─────────────────┐   │
│  │  Extractor  │→ │ Transformer  │→ │    S3 Loader    │   │
│  │ (Google API)│  │ (Pandas)     │  │  (boto3)        │   │
│  └─────────────┘  └──────────────┘  └─────────────────┘   │
│         ▲                ▲                                  │
│         │                │                                  │
│         │         ┌──────┴────────┐                        │
│         │         │ Reference File│                        │
│         │         │ (validación)  │                        │
│         │         └───────────────┘                        │
│         │                                                   │
│  ┌──────┴─────────────────────────────────────────────┐   │
│  │        AWS Secrets Manager                         │   │
│  │  Credenciales de Google Service Account           │   │
│  └────────────────────────────────────────────────────┘   │
└──────────────────┬───────────────────────────────────────┘
                   │ 2. Transform & Load
                   ▼
         ┌─────────────────────┐
         │   Amazon S3         │
         ├─────────────────────┤
         │ Data Bucket:        │
         │ - CSV procesado     │
         │ - Versionado        │
         │ - Cifrado S3        │
         │                     │
         │ Assets Bucket:      │
         │ - Archivos ref.     │
         │ - Configuración     │
         └──────────┬──────────┘
                    │ 3. Consume
                    ▼
         ┌─────────────────────┐
         │     Power BI        │
         │                     │
         │  Dashboards y       │
         │  Análisis           │
         └─────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│                  PROGRAMACIÓN AUTOMÁTICA                     │
│                                                              │
│  ┌────────────────────────────────────────┐                │
│  │   Amazon EventBridge Scheduler         │                │
│  │                                        │                │
│  │   Trigger: Lunes 7:00 AM UTC           │                │
│  │   (Ejecución semanal automática)       │                │
│  └────────────┬───────────────────────────┘                │
│               │                                             │
│               └──────► Lambda Invocation                    │
└──────────────────────────────────────────────────────────────┘
```

---

## Componentes de Infraestructura

### 1. Amazon S3 (Storage)

#### Bucket de Datos (`comunidades-energeticas-data`)
- **Propósito**: Almacenamiento del CSV procesado
- **Características**:
  - Versionado habilitado (mantiene historial de cambios)
  - Cifrado S3 Managed (SSE-S3)
  - Acceso bloqueado públicamente
  - Política de retención: RETAIN (no se elimina con el stack)
  - Lifecycle: Elimina versiones antiguas después de 90 días

#### Bucket de Assets (`comunidades-energeticas-assets`)
- **Propósito**: Almacenamiento de archivos de referencia
- **Contenido**:
  - `reference_files/Preguntas_Módulo_CaracterizaciónComunidades.xlsx`
  - Archivos de configuración
  - Scripts auxiliares
- **Características**:
  - Versionado habilitado
  - Cifrado S3 Managed
  - Acceso bloqueado públicamente

### 2. AWS Lambda

#### Función: `comunidades-energeticas-etl`
- **Runtime**: Python 3.11
- **Memoria**: 512 MB
- **Timeout**: 5 minutos
- **Reintentos**: 2 intentos en caso de fallo
- **Handler**: `lambda_function.lambda_handler`

#### Lambda Layer (Dependencias)
- **Librerías incluidas**:
  - `google-api-python-client==2.111.0` - Cliente de Google Sheets API
  - `google-auth==2.25.2` - Autenticación con Google
  - `pandas==2.1.4` - Procesamiento y transformación de datos
  - `openpyxl==3.1.2` - Lectura de archivos Excel de referencia
  - `numpy`, `pytz`, etc. (dependencias transitivas)

#### Variables de Entorno
```
GOOGLE_CREDENTIALS_SECRET = "comunidades-energeticas/google-credentials"
GOOGLE_SHEET_ID = "<ID del Google Sheet>"
SHEET_RANGE = "Sheet1"
DATA_BUCKET = "comunidades-energeticas-data"
OUTPUT_KEY = "comunidades_energeticas_procesado.csv"
REFERENCE_BUCKET = "comunidades-energeticas-assets"
REFERENCE_KEY = "reference_files/Preguntas_Módulo_CaracterizaciónComunidades.xlsx"
```

### 3. AWS Secrets Manager

#### Secret: `comunidades-energeticas/google-credentials`
- **Propósito**: Almacena credenciales de Google Service Account
- **Formato**: JSON con claves privadas de autenticación
- **Rotación**: Manual
- **Política de retención**: RETAIN

### 4. Amazon EventBridge Scheduler

#### Schedule: `comunidades-energeticas-weekly-etl`
- **Frecuencia**: Semanal
- **Trigger**: Lunes a las 7:00 AM UTC
- **Expresión cron**: `cron(0 7 ? * MON *)`
- **Estado**: ENABLED
- **Reintentos**: 2 intentos, máximo 1 hora de espera

### 5. IAM Roles y Permisos

#### Rol Lambda: `ETLLambdaRole`
**Permisos**:
- AWS Lambda Basic Execution (CloudWatch Logs)
- S3 Read en bucket de assets
- S3 Write en bucket de datos
- Secrets Manager Read del secret de Google

#### Rol Scheduler: `SchedulerRole`
**Permisos**:
- Lambda InvokeFunction

---

## Flujo de Datos

### Diagrama de Secuencia

```
┌────────────┐  ┌──────────┐  ┌─────────┐  ┌──────────┐  ┌──────┐
│EventBridge │  │  Lambda  │  │ Secrets │  │  Google  │  │  S3  │
│ Scheduler  │  │          │  │ Manager │  │  Sheets  │  │      │
└─────┬──────┘  └────┬─────┘  └────┬────┘  └────┬─────┘  └───┬──┘
      │              │              │             │            │
      │ 1. Trigger   │              │             │            │
      │─────────────>│              │             │            │
      │              │              │             │            │
      │              │ 2. Get Secret│             │            │
      │              │─────────────>│             │            │
      │              │              │             │            │
      │              │<─────────────│             │            │
      │              │ Credentials  │             │            │
      │              │              │             │            │
      │              │ 3. Extract Data            │            │
      │              │───────────────────────────>│            │
      │              │                            │            │
      │              │<───────────────────────────│            │
      │              │       Raw Data             │            │
      │              │                            │            │
      │              │ 4. Get Reference File      │            │
      │              │────────────────────────────────────────>│
      │              │                            │            │
      │              │<────────────────────────────────────────│
      │              │              │             │  Excel File│
      │              │              │             │            │
      │              │ 5. Transform & Process     │            │
      │              │──────────┐   │             │            │
      │              │          │   │             │            │
      │              │<─────────┘   │             │            │
      │              │ Clean Data   │             │            │
      │              │              │             │            │
      │              │ 6. Upload CSV to S3        │            │
      │              │────────────────────────────────────────>│
      │              │              │             │            │
      │              │<────────────────────────────────────────│
      │              │              │             │   Success  │
      │              │              │             │            │
      │<─────────────│              │             │            │
      │  Response    │              │             │            │
      │              │              │             │            │
```

### Flujo Detallado

1. **Trigger Inicial (T+0s)**
   - EventBridge Scheduler invoca Lambda los lunes a las 7:00 AM UTC
   - Lambda recibe el evento y contexto de ejecución

2. **Obtención de Credenciales (T+0.5s)**
   - Lambda solicita credenciales a Secrets Manager
   - Secrets Manager retorna JSON con Service Account de Google

3. **Extracción de Datos (T+1s - T+10s)**
   - Lambda construye cliente de Google Sheets API
   - Autentica usando Service Account credentials
   - Realiza petición GET al spreadsheet especificado
   - Recibe datos en formato matriz (array de arrays)
   - Convierte a DataFrame de pandas

4. **Carga de Referencia (T+10s - T+15s)**
   - Lambda descarga archivo Excel desde S3 Assets Bucket
   - Lee archivo usando openpyxl vía pandas
   - Carga datos de referencia para validación

5. **Transformación (T+15s - T+30s)**
   - Normalización de nombres de columnas
   - Limpieza de datos (espacios, nulos, duplicados)
   - Validación contra archivo de referencia (opcional)
   - Aplicación de reglas de negocio

6. **Carga a S3 (T+30s - T+35s)**
   - Conversión de DataFrame a CSV en memoria
   - Codificación UTF-8 con BOM (compatibilidad Power BI)
   - Upload a S3 Data Bucket
   - Creación automática de nueva versión

7. **Respuesta (T+35s)**
   - Lambda retorna código 200 con métricas
   - EventBridge registra ejecución exitosa
   - CloudWatch Logs almacena logs detallados

---

## Procesos de la Función Lambda

### Estructura de Clases

```python
┌─────────────────────────────────────────────────────────┐
│              lambda_function.py                         │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  ┌─────────────────────────────────────────┐           │
│  │   GoogleSheetsExtractor                 │           │
│  ├─────────────────────────────────────────┤           │
│  │ - credentials                           │           │
│  │ - service (Google API client)           │           │
│  ├─────────────────────────────────────────┤           │
│  │ + __init__(credentials_dict)            │           │
│  │ + extract_sheet_data(id, range)         │           │
│  │   → Returns: pandas.DataFrame           │           │
│  └─────────────────────────────────────────┘           │
│                                                         │
│  ┌─────────────────────────────────────────┐           │
│  │   DataTransformer                       │           │
│  ├─────────────────────────────────────────┤           │
│  │ - reference_data                        │           │
│  ├─────────────────────────────────────────┤           │
│  │ + __init__(reference_data)              │           │
│  │ + clean_data(df)                        │           │
│  │ + normalize_columns(df)                 │           │
│  │ + validate_and_normalize(df)            │           │
│  │ + transform(df)                         │           │
│  │   → Returns: pandas.DataFrame           │           │
│  └─────────────────────────────────────────┘           │
│                                                         │
│  ┌─────────────────────────────────────────┐           │
│  │   S3Loader                              │           │
│  ├─────────────────────────────────────────┤           │
│  │ - bucket_name                           │           │
│  ├─────────────────────────────────────────┤           │
│  │ + __init__(bucket_name)                 │           │
│  │ + load_csv(df, key)                     │           │
│  │   → Returns: bool                       │           │
│  └─────────────────────────────────────────┘           │
│                                                         │
│  ┌─────────────────────────────────────────┐           │
│  │   Funciones auxiliares                  │           │
│  ├─────────────────────────────────────────┤           │
│  │ + get_secret(secret_name)               │           │
│  │ + load_reference_file_from_s3()         │           │
│  │ + lambda_handler(event, context)        │           │
│  └─────────────────────────────────────────┘           │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

### 1. GoogleSheetsExtractor

**Responsabilidad**: Extracción de datos desde Google Sheets

**Proceso**:
1. Recibe credenciales de Service Account (JSON)
2. Crea objeto `Credentials` con scope readonly
3. Construye servicio de Google Sheets API v4
4. Ejecuta petición `spreadsheets().values().get()`
5. Recibe matriz de valores
6. Convierte a DataFrame (primera fila = headers)

**Manejo de Errores**:
- Sheet no encontrado → Exception con logging
- Sin datos → Retorna DataFrame vacío
- Error de autenticación → Propaga excepción

### 2. DataTransformer

**Responsabilidad**: Transformación y limpieza de datos

#### 2.1 Normalización de Columnas
```
Input:  ["  Nombre Comunidad  ", "fecha Creación", "email"]
Output: ["Nombre Comunidad", "fecha Creación", "email"]

Acciones:
- Strip() espacios inicio/fin
- Normaliza espacios múltiples a uno solo
- Reemplaza regex \s+ por espacio simple
```

#### 2.2 Limpieza de Datos
```
Proceso:
1. Eliminar filas completamente vacías
2. Para columnas de tipo texto:
   - Aplicar .strip() a todos los valores
   - Reemplazar '', 'nan', 'None' → None
3. Eliminar duplicados completos
4. Log de estadísticas (filas eliminadas)

Ejemplo:
Input:  100 filas (5 vacías, 3 duplicadas)
Output: 92 filas limpias
Log:    "Eliminados 3 registros duplicados"
        "Limpieza completada: 92 filas resultantes"
```

#### 2.3 Validación y Normalización
```
Si existe reference_data:
  - Validar valores contra opciones permitidas
  - Normalizar respuestas a formato estándar
  - Marcar valores inválidos

Si no existe:
  - Log warning
  - Retornar DataFrame sin validación adicional
```

#### 2.4 Pipeline de Transformación
```
transform(df):
  df = normalize_columns(df)
  df = clean_data(df)
  df = validate_and_normalize(df)
  return df
```

### 3. S3Loader

**Responsabilidad**: Carga de datos procesados a S3

**Proceso**:
1. Convierte DataFrame a CSV en memoria (BytesIO)
2. Configuración de CSV:
   - `index=False` (sin índice numérico)
   - `encoding='utf-8-sig'` (BOM para Excel/Power BI)
   - `sep=','` (delimitador coma)
   - `lineterminator='\n'` (saltos de línea Unix)
3. Sube a S3 con metadata:
   - `ContentType='text/csv'`
   - `ContentEncoding='utf-8'`
4. Retorna True si éxito, propaga excepción si falla

**Características S3**:
- Versionado automático (cada upload crea nueva versión)
- Sin sobrescritura destructiva
- Posibilidad de rollback a versiones previas

---

## Pipeline de Transformación

### Diagrama del Pipeline

```
┌──────────────────────────────────────────────────────────────────┐
│                   PIPELINE DE TRANSFORMACIÓN                     │
└──────────────────────────────────────────────────────────────────┘

Raw Data (Google Sheets)
│
│ Array de Arrays:
│ [
│   ["Nombre", "Email", "  Fecha  ", "Respuesta"],
│   ["Juan", "juan@email.com", "2024-01-15", "Si"],
│   ["", "", "", ""],
│   ["Juan", "juan@email.com", "2024-01-15", "Si"],  # Duplicado
│   ...
│ ]
│
▼
┌─────────────────────────────────────────────────────────────┐
│ PASO 1: Conversión a DataFrame                              │
│                                                             │
│ Input:  Lista de listas                                     │
│ Output: pandas.DataFrame con headers                        │
│                                                             │
│ Logs: "Datos extraídos: X filas, Y columnas"               │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│ PASO 2: Normalizar Columnas                                │
│                                                             │
│ Acciones:                                                   │
│  • Eliminar espacios al inicio/fin de nombres              │
│  • Normalizar espacios múltiples                           │
│  • ["  Fecha  "] → ["Fecha"]                               │
│                                                             │
│ Logs: "Normalizando nombres de columnas"                   │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│ PASO 3: Limpiar Datos                                      │
│                                                             │
│ Sub-pasos:                                                  │
│  3.1 Eliminar filas completamente vacías                   │
│      100 → 99 filas                                        │
│                                                             │
│  3.2 Limpiar espacios en columnas de texto                 │
│      "  Juan  " → "Juan"                                   │
│      "" → None                                             │
│      "nan" → None                                          │
│                                                             │
│  3.3 Eliminar duplicados completos                         │
│      99 → 98 filas                                         │
│                                                             │
│ Logs: "Eliminados 1 registros duplicados"                  │
│       "Limpieza completada: 98 filas resultantes"          │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│ PASO 4: Validar y Normalizar (con archivo de referencia)  │
│                                                             │
│ Si existe reference_data:                                   │
│  • Cargar preguntas y respuestas válidas                   │
│  • Validar contra opciones permitidas                      │
│  • Normalizar formato de respuestas                        │
│  • Marcar valores inválidos                                │
│                                                             │
│ Si no existe:                                               │
│  • Saltar validación                                       │
│  • Log warning                                             │
│                                                             │
│ Logs: "Validando datos contra archivo de referencia"       │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
Clean Data (DataFrame procesado)
│
│ DataFrame limpio:
│   Nombre  Email              Fecha       Respuesta
│ 0 Juan    juan@email.com     2024-01-15  Si
│ 1 María   maria@email.com    2024-01-16  No
│ ...
│
▼
┌─────────────────────────────────────────────────────────────┐
│ PASO 5: Convertir a CSV                                    │
│                                                             │
│ Configuración:                                              │
│  • Encoding: UTF-8 con BOM                                 │
│  • Separador: coma (,)                                     │
│  • Line terminator: \n                                     │
│  • Sin índice                                              │
│                                                             │
│ Output: BytesIO buffer con CSV                             │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│ PASO 6: Cargar a S3                                        │
│                                                             │
│ Destino: s3://comunidades-energeticas-data/               │
│          comunidades_energeticas_procesado.csv             │
│                                                             │
│ Metadata:                                                   │
│  • ContentType: text/csv                                   │
│  • ContentEncoding: utf-8                                  │
│  • Versión: Auto-generada por S3                           │
│                                                             │
│ Logs: "CSV cargado exitosamente: X filas"                  │
└─────────────────────────────────────────────────────────────┘
```

### Métricas del Pipeline

**Métricas registradas**:
- Filas extraídas de Google Sheets
- Columnas en datos raw
- Filas eliminadas (vacías)
- Duplicados eliminados
- Filas finales procesadas
- Tamaño del archivo CSV generado
- Tiempo total de ejecución

**Ejemplo de logs**:
```
[INFO] Extrayendo datos de Google Sheet: <id>, rango: Sheet1
[INFO] Datos extraídos exitosamente: 100 filas, 15 columnas
[INFO] Normalizando nombres de columnas
[INFO] Iniciando limpieza de datos
[INFO] Eliminados 3 registros duplicados
[INFO] Limpieza completada: 97 filas resultantes
[INFO] Validando datos contra archivo de referencia
[INFO] Cargando CSV a S3: s3://comunidades-energeticas-data/comunidades_energeticas_procesado.csv
[INFO] CSV cargado exitosamente: 97 filas
[INFO] Proceso ETL completado exitosamente
```

---

## Seguridad y Permisos

### Modelo de Seguridad

```
┌─────────────────────────────────────────────────────────────┐
│                    CAPAS DE SEGURIDAD                       │
└─────────────────────────────────────────────────────────────┘

1. AUTENTICACIÓN
   ├─ Google Service Account (OAuth 2.0)
   │  └─ Scope: spreadsheets.readonly (mínimo privilegio)
   │
   ├─ AWS IAM Roles (AssumeRole)
   │  ├─ Lambda Execution Role
   │  └─ Scheduler Execution Role
   │
   └─ AWS Secrets Manager
      └─ Cifrado en reposo (AWS KMS)

2. AUTORIZACIÓN
   ├─ IAM Policies (Least Privilege)
   │  ├─ Lambda → S3 Read (Assets Bucket)
   │  ├─ Lambda → S3 Write (Data Bucket)
   │  ├─ Lambda → Secrets Manager Read (specific secret)
   │  └─ Scheduler → Lambda Invoke (specific function)
   │
   └─ S3 Bucket Policies
      └─ Block Public Access: ENABLED

3. CIFRADO
   ├─ En Tránsito
   │  ├─ HTTPS para Google Sheets API
   │  ├─ TLS 1.2+ para AWS APIs
   │  └─ VPC Endpoints (opcional, no implementado)
   │
   └─ En Reposo
      ├─ S3: SSE-S3 (Server-Side Encryption)
      ├─ Secrets Manager: KMS encryption
      └─ CloudWatch Logs: Encrypted

4. AUDITORÍA
   ├─ CloudWatch Logs
   │  ├─ Todos los eventos de Lambda
   │  ├─ Retención: 30 días
   │  └─ No se logean credenciales
   │
   ├─ S3 Access Logs (opcional, no habilitado)
   └─ CloudTrail (auditoría de API calls)

5. NETWORK SECURITY
   ├─ Lambda: No en VPC (acceso público a internet necesario)
   ├─ S3: Private endpoints
   └─ No IPs públicas estáticas
```

### Principio de Menor Privilegio

**Lambda Role Permissions**:
```json
{
  "Effect": "Allow",
  "Action": [
    "logs:CreateLogGroup",
    "logs:CreateLogStream",
    "logs:PutLogEvents"
  ],
  "Resource": "arn:aws:logs:*:*:*"
}

{
  "Effect": "Allow",
  "Action": [
    "s3:GetObject"
  ],
  "Resource": "arn:aws:s3:::comunidades-energeticas-assets/*"
}

{
  "Effect": "Allow",
  "Action": [
    "s3:PutObject",
    "s3:PutObjectAcl"
  ],
  "Resource": "arn:aws:s3:::comunidades-energeticas-data/*"
}

{
  "Effect": "Allow",
  "Action": [
    "secretsmanager:GetSecretValue"
  ],
  "Resource": "arn:aws:secretsmanager:*:*:secret:comunidades-energeticas/google-credentials-*"
}
```

**Scheduler Role Permissions**:
```json
{
  "Effect": "Allow",
  "Action": [
    "lambda:InvokeFunction"
  ],
  "Resource": "arn:aws:lambda:*:*:function:comunidades-energeticas-etl"
}
```

### Protección de Credenciales

1. **NO** hardcodear credenciales en código
2. **SI** usar AWS Secrets Manager
3. **NO** logear valores de secretos
4. **SI** rotar credenciales periódicamente
5. **NO** compartir Service Account key files
6. **SI** usar IAM roles para permisos AWS

---

## Monitoreo y Logs

### CloudWatch Logs

**Log Groups**:
```
/aws/lambda/comunidades-energeticas-etl
├─ Retention: 30 días
├─ Encryption: Enabled
└─ Log Streams: Uno por invocación de Lambda
```

**Niveles de Log**:
- `INFO`: Eventos normales de ejecución
- `WARNING`: Condiciones anormales pero manejables
- `ERROR`: Errores que causan fallo del proceso

**Eventos Logeados**:
```python
# Inicio
"Iniciando proceso ETL"
"Event: {event_json}"

# Extracción
"Obteniendo secreto: {secret_name}"
"Extrayendo datos de Google Sheet: {id}, rango: {range}"
"Datos extraídos exitosamente: {rows} filas, {cols} columnas"

# Transformación
"Normalizando nombres de columnas"
"Iniciando limpieza de datos"
"Eliminados {n} registros duplicados"
"Limpieza completada: {rows} filas resultantes"
"Validando datos contra archivo de referencia"

# Carga
"Cargando archivo de referencia: s3://{bucket}/{key}"
"Archivo de referencia cargado: {rows} filas"
"Cargando CSV a S3: s3://{bucket}/{key}"
"CSV cargado exitosamente: {rows} filas"

# Finalización
"Proceso ETL completado exitosamente"

# Errores
"Error extrayendo datos de Google Sheets: {error}"
"Error cargando archivo de referencia: {error}"
"Error cargando CSV a S3: {error}"
"Error en proceso ETL: {error}"
```

### CloudWatch Metrics

**Métricas Lambda Automáticas**:
- `Invocations`: Número de ejecuciones
- `Duration`: Tiempo de ejecución (ms)
- `Errors`: Número de errores
- `Throttles`: Invocaciones limitadas
- `ConcurrentExecutions`: Ejecuciones concurrentes
- `MemoryUsed`: Memoria utilizada (MB)

**Alarmas Recomendadas**:
```
1. Error Rate > 0
   └─ Notificar a equipo de operaciones

2. Duration > 240000ms (4 minutos)
   └─ Warning de timeout cercano

3. Throttles > 0
   └─ Incrementar concurrencia reservada
```

### EventBridge Metrics

**Métricas de Schedule**:
- `Invocations`: Triggers enviados
- `FailedInvocations`: Triggers fallidos
- `ThrottledRules`: Rules limitadas

### S3 Metrics

**Storage Metrics**:
- `BucketSizeBytes`: Tamaño total del bucket
- `NumberOfObjects`: Cantidad de objetos

**Request Metrics** (si se habilitan):
- `GetRequests`: Lecturas
- `PutRequests`: Escrituras
- `4xxErrors`: Errores de cliente
- `5xxErrors`: Errores de servidor

### Dashboard Recomendado

```
┌─────────────────────────────────────────────────────────────┐
│          CloudWatch Dashboard - ETL Comunidades             │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  [Lambda Invocations]    [Lambda Duration]                 │
│   Graph: 7 días           Graph: 7 días                     │
│   Estadística: Sum        Estadística: Average              │
│                                                             │
│  [Lambda Error Rate]     [Lambda Memory Used]              │
│   Graph: 7 días           Graph: 7 días                     │
│   Estadística: Sum        Estadística: Max                  │
│                                                             │
│  [S3 Data Bucket Size]   [EventBridge Success Rate]        │
│   Graph: 30 días          Graph: 7 días                     │
│   Estadística: Average    Estadística: %                    │
│                                                             │
│  [Recent Logs]                                              │
│   Últimos 50 eventos con nivel ERROR                        │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## Anexos

### A. Comandos Útiles

#### Despliegue
```bash
# Bootstrap (primera vez)
cdk bootstrap aws://826136930749/us-east-1

# Sintetizar stack
cdk synth

# Desplegar
cdk deploy

# Destruir
cdk destroy
```

#### Monitoreo
```bash
# Ver logs en tiempo real
aws logs tail /aws/lambda/comunidades-energeticas-etl --follow

# Invocar manualmente Lambda
aws lambda invoke \
  --function-name comunidades-energeticas-etl \
  --payload '{}' \
  response.json

# Ver versiones de objetos S3
aws s3api list-object-versions \
  --bucket comunidades-energeticas-data \
  --prefix comunidades_energeticas_procesado.csv
```

### B. Troubleshooting

**Problema**: Lambda timeout
- **Causa**: Procesamiento de muchos datos
- **Solución**: Incrementar timeout o memoria

**Problema**: Error de autenticación Google
- **Causa**: Credenciales inválidas o expiradas
- **Solución**: Actualizar secret en Secrets Manager

**Problema**: Archivo de referencia no encontrado
- **Causa**: Key incorrecto o archivo no existe
- **Solución**: Verificar que archivo esté en S3 Assets Bucket

**Problema**: CSV corrupto en Power BI
- **Causa**: Encoding incorrecto
- **Solución**: Verificar UTF-8 con BOM (`utf-8-sig`)

### C. Costos Estimados (Mensual)

```
Lambda:
  - Invocaciones: 4/mes (semanales)
  - Duración promedio: 30s
  - Memoria: 512MB
  - Costo: ~$0.00 (Free Tier)

S3:
  - Storage: ~10MB
  - Requests: ~20/mes
  - Costo: ~$0.00 (Free Tier)

Secrets Manager:
  - Secrets: 1
  - Requests: 4/mes
  - Costo: ~$0.40/mes

EventBridge:
  - Rules: 1
  - Invocations: 4/mes
  - Costo: $0.00 (Free Tier)

CloudWatch Logs:
  - Ingestion: ~5MB/mes
  - Storage: 30 días
  - Costo: ~$0.00 (Free Tier)

TOTAL ESTIMADO: ~$0.40 - $0.50/mes
```

### D. Referencias

- [AWS CDK Documentation](https://docs.aws.amazon.com/cdk/)
- [AWS Lambda Developer Guide](https://docs.aws.amazon.com/lambda/)
- [Google Sheets API v4](https://developers.google.com/sheets/api)
- [Pandas Documentation](https://pandas.pydata.org/docs/)
- [AWS S3 Best Practices](https://docs.aws.amazon.com/AmazonS3/latest/userguide/best-practices.html)

---

**Documento generado**: 2026-01-10
**Versión**: 1.0
**Stack**: ComunidadesEnergeticasStack
**AWS Account**: 826136930749
**Región**: us-east-1
