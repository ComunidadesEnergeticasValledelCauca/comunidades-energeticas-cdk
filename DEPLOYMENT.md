# Guía de Despliegue Paso a Paso

## ✅ Checklist Pre-Despliegue

- [ ] AWS CLI instalado y configurado
- [ ] Python 3.11+ instalado
- [ ] Node.js 18+ instalado
- [ ] Docker instalado y corriendo
- [ ] AWS CDK CLI instalado (`npm install -g aws-cdk`)
- [ ] Credenciales de Google Service Account creadas
- [ ] Google Sheet ID obtenido
- [ ] Permisos necesarios en cuenta AWS

## 🎯 Paso 1: Configurar Credenciales AWS

```bash
# Opción 1: Configurar AWS CLI
aws configure
# AWS Access Key ID: YOUR_ACCESS_KEY
# AWS Secret Access Key: YOUR_SECRET_KEY
# Default region name: us-east-1
# Default output format: json

# Opción 2: Variables de entorno
export AWS_ACCESS_KEY_ID="YOUR_ACCESS_KEY"
export AWS_SECRET_ACCESS_KEY="YOUR_SECRET_KEY"
export AWS_DEFAULT_REGION="us-east-1"

# Verificar credenciales
aws sts get-caller-identity
```

## 🎯 Paso 2: Clonar y Preparar Proyecto

```bash
# Navegar al directorio del proyecto
cd comunidades-energeticas-cdk

# Crear entorno virtual
python3 -m venv .venv

# Activar entorno virtual
# En macOS/Linux:
source .venv/bin/activate
# En Windows:
.venv\Scripts\activate

# Verificar versión de Python
python --version  # Debe ser 3.11+

# Instalar dependencias CDK
pip install -r requirements.txt
```

## 🎯 Paso 3: Configurar Google Service Account

### 3.1 Crear Service Account

1. Ve a [Google Cloud Console](https://console.cloud.google.com)
2. Selecciona o crea un proyecto
3. Navega a **APIs & Services** → **Credentials**
4. Click **Create Credentials** → **Service Account**
5. Completa:
   - Service account name: `comunidades-energeticas-etl`
   - Service account ID: `comunidades-energeticas-etl`
   - Description: `ETL para extraer datos de Google Sheets`
6. Click **Create and Continue**
7. Skip roles (opcional para Sheets)
8. Click **Done**

### 3.2 Generar Credenciales JSON

1. En la lista de Service Accounts, click en el que creaste
2. Ve a la pestaña **Keys**
3. Click **Add Key** → **Create new key**
4. Selecciona **JSON**
5. Click **Create**
6. Se descargará automáticamente un archivo JSON (guárdalo de forma segura)

### 3.3 Habilitar Google Sheets API

1. En Google Cloud Console, ve a **APIs & Services** → **Library**
2. Busca "Google Sheets API"
3. Click en el resultado y luego **Enable**

### 3.4 Compartir Google Sheet

1. Abre tu Google Sheet
2. Click en **Share**
3. Añade el email del service account (está en el archivo JSON, campo `client_email`)
4. Asigna permisos de **Viewer** o **Editor**
5. Desactiva "Notify people" y click **Share**

### 3.5 Obtener Sheet ID

El ID está en la URL del Google Sheet:
```
https://docs.google.com/spreadsheets/d/ESTE_ES_EL_SHEET_ID/edit
```

## 🎯 Paso 4: Configurar Variables de Entorno

```bash
# Copiar template
cp .env.example .env

# Editar archivo .env
nano .env  # o usa tu editor preferido
```

Configurar valores en `.env`:

```ini
# Reemplazar con tu información
AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE    # Tu AWS Access Key ID
AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI...    # Tu AWS Secret Access Key
AWS_REGION=us-east-1                      # Región de despliegue
ENVIRONMENT=production                    # production, staging, dev
GOOGLE_SHEET_ID=1AbC...XyZ                # ID del Google Sheet
SHEET_RANGE=Sheet1                        # Nombre de la hoja o rango
```

**Importante:**
- Obtén tus credenciales AWS desde [IAM Console](https://console.aws.amazon.com/iam/)
- Estas credenciales se usan para autenticación y despliegue
- Nunca subas el archivo `.env` a repositorios públicos

## 🎯 Paso 5: Bootstrap CDK (Solo Primera Vez)

```bash
# Bootstrap CDK en tu cuenta AWS
cdk bootstrap aws://ACCOUNT_ID/REGION

# Ejemplo:
cdk bootstrap aws://123456789012/us-east-1
```

Esto crea recursos necesarios para CDK (S3 bucket, ECR repo, etc.).

## 🎯 Paso 6: Validar Configuración CDK

```bash
# Verificar que CDK puede sintetizar el template
cdk synth

# Revisar diferencias (debe mostrar todos los recursos nuevos)
cdk diff
```

Deberías ver outputs como:
- Stack ComunidadesEnergeticasStack
- IAM roles
- S3 buckets
- Lambda function
- EventBridge schedule
- Secrets Manager secret

## 🎯 Paso 7: Desplegar Infraestructura

```bash
# Desplegar stack
cdk deploy

# CDK preguntará: "Do you wish to deploy these changes (y/n)?"
# Revisar los cambios y responder: y
```

El proceso tarda ~2-5 minutos. CDK mostrará:
- ✅ Creación de recursos
- 📊 Outputs con información importante

**Guarda los Outputs**, especialmente:
- `DataBucketName`: Nombre del bucket de datos
- `AssetsBucketName`: Nombre del bucket de assets
- `SecretName`: Nombre del secret en Secrets Manager
- `OutputCSVPath`: Ubicación del CSV procesado

## 🎯 Paso 8: Configurar Secret de Google

```bash
# Opción 1: Desde archivo JSON local
aws secretsmanager put-secret-value \
    --secret-id comunidades-energeticas/google-credentials \
    --secret-string file://path/to/tu-google-credentials.json

# Ejemplo:
aws secretsmanager put-secret-value \
    --secret-id comunidades-energeticas/google-credentials \
    --secret-string file://~/Downloads/comunidades-energeticas-etl-abc123.json

# Opción 2: Copiar JSON y pegar manualmente
# 1. Ve a AWS Console → Secrets Manager
# 2. Busca "comunidades-energeticas/google-credentials"
# 3. Click "Retrieve secret value" → "Edit"
# 4. Pega todo el contenido del archivo JSON
# 5. Click "Save"
```

Verificar secret:
```bash
aws secretsmanager get-secret-value \
    --secret-id comunidades-energeticas/google-credentials \
    --query SecretString --output text | head -c 100
```

## 🎯 Paso 9: Subir Archivos de Referencia

```bash
# Obtener nombre del bucket de assets
ASSETS_BUCKET=$(aws cloudformation describe-stacks \
    --stack-name ComunidadesEnergeticasStack \
    --query 'Stacks[0].Outputs[?OutputKey==`AssetsBucketName`].OutputValue' \
    --output text)

echo "Assets Bucket: $ASSETS_BUCKET"

# Crear carpeta de referencia en S3
aws s3api put-object \
    --bucket $ASSETS_BUCKET \
    --key reference_files/

# Subir archivo de preguntas/respuestas
aws s3 cp "reference_files/Preguntas_Módulo_CaracterizaciónComunidades.xlsx" \
    s3://$ASSETS_BUCKET/reference_files/

# Verificar
aws s3 ls s3://$ASSETS_BUCKET/reference_files/
```

## 🎯 Paso 10: Probar Ejecución Manual

```bash
# Invocar Lambda manualmente
aws lambda invoke \
    --function-name comunidades-energeticas-etl \
    --payload '{}' \
    --cli-binary-format raw-in-base64-out \
    response.json

# Ver resultado
cat response.json

# Debería mostrar algo como:
# {
#   "statusCode": 200,
#   "body": "{\"message\": \"ETL ejecutado exitosamente\", \"records_processed\": 42, ...}"
# }
```

## 🎯 Paso 11: Verificar CSV Generado

```bash
# Obtener nombre del bucket de datos
DATA_BUCKET=$(aws cloudformation describe-stacks \
    --stack-name ComunidadesEnergeticasStack \
    --query 'Stacks[0].Outputs[?OutputKey==`DataBucketName`].OutputValue' \
    --output text)

# Listar archivos
aws s3 ls s3://$DATA_BUCKET/

# Descargar CSV
aws s3 cp s3://$DATA_BUCKET/comunidades_energeticas_procesado.csv ./output.csv

# Verificar contenido (primeras líneas)
head -n 5 output.csv
```

## 🎯 Paso 12: Verificar Schedule Automático

```bash
# Ver estado del schedule
aws scheduler get-schedule \
    --name comunidades-energeticas-weekly-etl

# Debería mostrar:
# - State: ENABLED
# - ScheduleExpression: cron(0 7 ? * MON *)
# - ScheduleExpressionTimezone: UTC
# - Target: Lambda ARN
```

**Nota:** El schedule está configurado para ejecutarse **los lunes a las 7:00 AM UTC**.

## 🎯 Paso 13: Monitorear Logs

```bash
# Ver logs en tiempo real
aws logs tail /aws/lambda/comunidades-energeticas-etl --follow

# Ver logs de la última hora
aws logs tail /aws/lambda/comunidades-energeticas-etl --since 1h

# Buscar errores
aws logs tail /aws/lambda/comunidades-energeticas-etl --filter-pattern "ERROR"
```

## ✅ Verificación Post-Despliegue

- [ ] Secret de Google configurado correctamente
- [ ] Archivo de referencia subido a S3
- [ ] Lambda ejecuta sin errores
- [ ] CSV se genera en S3
- [ ] CSV tiene contenido válido (UTF-8, headers, datos)
- [ ] EventBridge Scheduler está habilitado
- [ ] Logs visibles en CloudWatch

## 🔧 Troubleshooting

### Error: "Unable to locate credentials"

```bash
# Verificar credenciales AWS
aws sts get-caller-identity

# Si falla, reconfigurar
aws configure
```

### Error: "Unauthorized" al acceder a Google Sheets

1. Verificar que el Service Account tiene acceso al Sheet
2. Verificar que Google Sheets API está habilitada
3. Verificar que el secret en AWS tiene las credenciales correctas

```bash
# Verificar secret
aws secretsmanager get-secret-value \
    --secret-id comunidades-energeticas/google-credentials
```

### Error: Lambda timeout

Aumentar timeout en `lib/comunidades_energeticas_stack.py`:

```python
timeout=Duration.minutes(10),  # Aumentar de 5 a 10 minutos
```

Redesplegar:
```bash
cdk deploy
```

### CSV vacío o con formato incorrecto

Revisar logs de Lambda:
```bash
aws logs tail /aws/lambda/comunidades-energeticas-etl --since 1h
```

Ejecutar Lambda manualmente con logging detallado.

## 🔄 Actualizar Código

```bash
# Editar código Lambda
nano lambda/etl_function/lambda_function.py

# O editar stack
nano lib/comunidades_energeticas_stack.py

# Ver cambios
cdk diff

# Redesplegar
cdk deploy
```

## 🧹 Desplegar en Otra Región/Cuenta

```bash
# Actualizar .env
nano .env
# Cambiar AWS_REGION y/o AWS_ACCOUNT_ID

# Bootstrap nueva región/cuenta
cdk bootstrap aws://NEW_ACCOUNT_ID/NEW_REGION

# Desplegar
cdk deploy
```

## 📞 Soporte

Para problemas:
1. Revisar logs de CloudWatch
2. Verificar configuración de variables de entorno
3. Verificar permisos IAM
4. Consultar documentación de AWS CDK

---

**¡Despliegue completado exitosamente!** 🎉
