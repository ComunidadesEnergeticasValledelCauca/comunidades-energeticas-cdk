#!/usr/bin/env python3
"""
Aplicación CDK principal - Comunidades Energéticas ETL
"""
import os
import aws_cdk as cdk
from lib.comunidades_energeticas_stack import ComunidadesEnergeticasStack
from dotenv import load_dotenv

# Cargar variables de entorno desde .env
load_dotenv()

app = cdk.App()

# Obtener configuración de AWS desde variables de entorno
aws_account = os.getenv('CDK_DEFAULT_ACCOUNT', '826136930749')
aws_region = os.getenv('CDK_DEFAULT_REGION', 'us-east-1')

# Crear stack
ComunidadesEnergeticasStack(
    app,
    "ComunidadesEnergeticasStack",
    env=cdk.Environment(
        account=aws_account,
        region=aws_region
    ),
    description="Stack ETL serverless para Comunidades Energéticas - Google Sheets a S3 CSV",
    tags={
        "Project": "ComunidadesEnergeticas",
        "Environment": os.getenv('ENVIRONMENT', 'production'),
        "ManagedBy": "CDK"
    }
)

app.synth()
