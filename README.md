# ETL Serverless - Comunidades Energéticas

Arquitectura serverless completa en AWS para extraer datos de Google Sheets, transformarlos y cargarlos a S3 como CSV para consumo por Power BI.

## 🏗️ Arquitectura

```
EventBridge Scheduler (6:00 AM UTC)
           │
           ▼
    Lambda Function (Python 3.11)
    ├── Extrae: Google Sheets API
    ├── Transforma: pandas + validación
    └── Carga: S3 CSV (UTF-8)
           │
           ▼
    S3 Data Bucket
    └── comunidades_energeticas_procesado.csv
           │
           ▼
    Power BI Online
```

### Componentes

- **Lambda ETL Function**: Lógica de extracción, transformación y carga
- **S3 Data Bucket**: Almacén del CSV procesado
- **S3 Assets Bucket**: Archivos de referencia y código
- **Secrets Manager**: Credenciales de Google API
- **EventBridge Scheduler**: Ejecución programada diaria
- **CloudWatch Logs**: Logging y monitoreo

## 📋 Pre-requisitos

1. **AWS CLI** configurado con credenciales
2. **Python 3.11+** instalado
3. **Node.js 18+** (para AWS CDK CLI)
4. **Docker** (para construir Lambda layers)
5. **Credenciales de Google Service Account** con acceso a Sheets API

## 🚀 Instalación

### 1. Clonar y configurar entorno

```bash
# Crear entorno virtual Python
python3 -m venv .venv
source .venv/bin/activate  # En Windows: .venv\Scripts\activate

# Instalar dependencias CDK
pip install -r requirements.txt

# Instalar AWS CDK CLI (si no está instalado)
npm install -g aws-cdk
```

### 2. Configurar variables de entorno

```bash
# Copiar template de configuración
cp .env.example .env

# Editar .env con tus valores
nano .env
```

Configurar en `.env`:
```ini
AWS_ACCESS_KEY_ID=tu-access-key-id
AWS_SECRET_ACCESS_KEY=tu-secret-access-key
AWS_REGION=us-east-1
ENVIRONMENT=production
GOOGLE_SHEET_ID=tu-google-sheet-id-aqui
SHEET_RANGE=Sheet1
```

**Nota:** Las credenciales `AWS_ACCESS_KEY_ID` y `AWS_SECRET_ACCESS_KEY` se usan tanto para autenticación de AWS CLI como para determinar la cuenta de despliegue.

### 3. Crear Google Service Account

1. Ve a [Google Cloud Console](https://console.cloud.google.com)
2. Crea un nuevo proyecto o selecciona uno existente
3. Habilita **Google Sheets API**
4. Crea credenciales → Service Account
5. Descarga el archivo JSON de credenciales
6. Comparte tu Google Sheet con el email del service account (editor/viewer)

### 4. Bootstrap AWS CDK (primera vez)

```bash
cdk bootstrap aws://ACCOUNT-ID/REGION
```

### 5. Desplegar infraestructura

```bash
# Ver cambios que se aplicarán
cdk diff

# Desplegar stack
cdk deploy
```

Confirma cuando CDK pregunte sobre la creación de recursos IAM.

### 6. Configurar secreto de Google

Después del deploy, actualiza el secreto con tus credenciales:

```bash
# Opción 1: Desde archivo JSON
aws secretsmanager put-secret-value \
    --secret-id comunidades-energeticas/google-credentials \
    --secret-string file://path/to/google-credentials.json

# Opción 2: Desde consola AWS
# Ve a Secrets Manager → comunidades-energeticas/google-credentials → Store a new secret value
```

### 7. Subir archivos de referencia a S3

```bash
# Obtener nombre del bucket de assets (desde CDK outputs)
ASSETS_BUCKET=$(aws cloudformation describe-stacks \
    --stack-name ComunidadesEnergeticasStack \
    --query 'Stacks[0].Outputs[?OutputKey==`AssetsBucketName`].OutputValue' \
    --output text)

# Subir archivo de preguntas/respuestas
aws s3 cp "reference_files/Preguntas_Módulo_CaracterizaciónComunidades.xlsx" \
    s3://${ASSETS_BUCKET}/reference_files/
```

## 🔧 Uso

### Ejecución manual

```bash
# Invocar Lambda directamente
aws lambda invoke \
    --function-name comunidades-energeticas-etl \
    --payload '{}' \
    response.json

# Ver resultado
cat response.json
```

### Ejecución automática

La Lambda se ejecuta automáticamente **todos los lunes a las 7:00 AM UTC** vía EventBridge Scheduler.

Para modificar el horario, edita el cron expression en `lib/comunidades_energeticas_stack.py`:

```python
schedule_expression="cron(0 7 ? * MON *)",  # 7:00 AM UTC los lunes
```

Ejemplos de otros horarios:
- Diario a las 6 AM: `cron(0 6 * * ? *)`
- Lunes y viernes a las 9 AM: `cron(0 9 ? * MON,FRI *)`
- Primer día del mes a las 8 AM: `cron(0 8 1 * ? *)`

### Verificar CSV procesado

```bash
# Listar archivos en bucket de datos
DATA_BUCKET=$(aws cloudformation describe-stacks \
    --stack-name ComunidadesEnergeticasStack \
    --query 'Stacks[0].Outputs[?OutputKey==`DataBucketName`].OutputValue' \
    --output text)

aws s3 ls s3://${DATA_BUCKET}/

# Descargar CSV
aws s3 cp s3://${DATA_BUCKET}/comunidades_energeticas_procesado.csv ./
```

## 📊 Conectar Power BI

1. En Power BI Desktop: **Get Data** → **Web**
2. Configura credenciales AWS (IAM Access Key o AWS IAM role)
3. URL del archivo: `s3://BUCKET-NAME/comunidades_energeticas_procesado.csv`
4. O usa AWS S3 connector nativo de Power BI

## 📝 Logs y Monitoreo

### Ver logs de Lambda

```bash
# Ver logs en tiempo real
aws logs tail /aws/lambda/comunidades-energeticas-etl --follow

# Ver logs de última ejecución
aws logs tail /aws/lambda/comunidades-energeticas-etl --since 1h
```

### CloudWatch Insights query

```sql
fields @timestamp, @message
| filter @message like /ERROR/ or @message like /WARN/
| sort @timestamp desc
| limit 100
```

## 🛠️ Desarrollo

### Estructura del proyecto

```
.
├── app.py                          # Punto de entrada CDK
├── cdk.json                        # Configuración CDK
├── requirements.txt                # Dependencias CDK
├── .env                            # Variables de entorno (no committear)
├── lib/
│   ├── __init__.py
│   └── comunidades_energeticas_stack.py  # Definición de infraestructura
├── lambda/
│   ├── etl_function/
│   │   ├── lambda_function.py      # Código Lambda ETL
│   │   └── requirements.txt        # Dependencias Lambda
│   └── layers/
│       └── python/
│           └── requirements.txt    # Dependencias del layer
└── reference_files/                # Archivos de referencia (Excel)
    └── Preguntas_Módulo_CaracterizaciónComunidades.xlsx
```

### Modificar función Lambda

1. Edita `lambda/etl_function/lambda_function.py`
2. Despliega cambios: `cdk deploy`
3. CDK detecta cambios y actualiza solo la Lambda

### Actualizar dependencias

```bash
# Actualizar dependencias del layer
pip install --upgrade -r lambda/layers/python/requirements.txt

# Redesplegar
cdk deploy
```

### Tests locales

```bash
# Instalar dependencias localmente
cd lambda/etl_function
pip install -r requirements.txt

# Ejecutar Lambda localmente (requiere configurar env vars)
python -c "from lambda_function import lambda_handler; lambda_handler({}, None)"
```

## 🔐 Seguridad

### Mejores prácticas implementadas

- ✅ Secrets Manager para credenciales de Google
- ✅ IAM roles con permisos mínimos (least privilege)
- ✅ S3 buckets con encriptación en reposo (SSE-S3)
- ✅ Block public access en todos los buckets
- ✅ Versionado de buckets habilitado
- ✅ CloudWatch logs con retención de 30 días
- ✅ Retry automático en Lambda y EventBridge

### Recomendaciones adicionales

- Habilitar AWS CloudTrail para auditoría
- Configurar S3 bucket policies restrictivas
- Rotar credenciales de Google periódicamente
- Implementar alertas de CloudWatch para errores

## 🧹 Limpieza

### Eliminar toda la infraestructura

```bash
# ADVERTENCIA: Esto eliminará todos los recursos
# Los buckets con RemovalPolicy.RETAIN no se eliminarán automáticamente

cdk destroy

# Eliminar buckets manualmente si es necesario
aws s3 rb s3://BUCKET-NAME --force
```

## 📚 Referencias

- [AWS CDK Python Reference](https://docs.aws.amazon.com/cdk/api/v2/python/)
- [Google Sheets API Python](https://developers.google.com/sheets/api/quickstart/python)
- [AWS Lambda Best Practices](https://docs.aws.amazon.com/lambda/latest/dg/best-practices.html)
- [Power BI S3 Connector](https://docs.microsoft.com/power-bi/connect-data/desktop-connect-to-web)

## 🤝 Contribuciones

1. Fork el proyecto
2. Crea una rama: `git checkout -b feature/nueva-funcionalidad`
3. Commit: `git commit -am 'Añadir nueva funcionalidad'`
4. Push: `git push origin feature/nueva-funcionalidad`
5. Crea un Pull Request

## 📄 Licencia

Este proyecto es privado. Todos los derechos reservados.

---

**Desarrollado con AWS CDK + Python** 🚀
