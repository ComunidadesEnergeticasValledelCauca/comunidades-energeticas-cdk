"""
ETL Lambda Function - Comunidades Energéticas
Extrae datos de Google Sheets, los transforma y carga a S3 en formato CSV
"""
import json
import os
import logging
import boto3
import pandas as pd
from io import BytesIO
from typing import Dict, List, Optional
from google.oauth2 import service_account
from googleapiclient.discovery import build
from botocore.exceptions import ClientError

# Configuración de logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Clientes AWS
s3_client = boto3.client('s3')
secrets_client = boto3.client('secretsmanager')


class GoogleSheetsExtractor:
    """Maneja la extracción de datos desde Google Sheets"""

    def __init__(self, credentials_dict: Dict):
        """
        Inicializa el cliente de Google Sheets

        Args:
            credentials_dict: Credenciales de servicio de Google en formato dict
        """
        self.credentials = service_account.Credentials.from_service_account_info(
            credentials_dict,
            scopes=['https://www.googleapis.com/auth/spreadsheets.readonly']
        )
        self.service = build('sheets', 'v4', credentials=self.credentials)

    def extract_sheet_data(self, spreadsheet_id: str, range_name: str) -> pd.DataFrame:
        """
        Extrae datos de una hoja específica

        Args:
            spreadsheet_id: ID del Google Sheet
            range_name: Rango a extraer (ej: 'Sheet1!A1:Z1000')

        Returns:
            DataFrame con los datos extraídos
        """
        try:
            logger.info(f"Extrayendo datos de Google Sheet: {spreadsheet_id}, rango: {range_name}")

            result = self.service.spreadsheets().values().get(
                spreadsheetId=spreadsheet_id,
                range=range_name
            ).execute()

            values = result.get('values', [])

            if not values:
                logger.warning("No se encontraron datos en el sheet")
                return pd.DataFrame()

            # Primera fila como headers
            df = pd.DataFrame(values[1:], columns=values[0])
            logger.info(f"Datos extraídos exitosamente: {len(df)} filas, {len(df.columns)} columnas")

            return df

        except Exception as e:
            logger.error(f"Error extrayendo datos de Google Sheets: {str(e)}")
            raise


class DataTransformer:
    """Maneja la transformación y normalización de datos"""

    def __init__(self, reference_data: Optional[pd.DataFrame] = None):
        """
        Inicializa el transformador

        Args:
            reference_data: DataFrame con preguntas y respuestas válidas
        """
        self.reference_data = reference_data

    def clean_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Limpia datos básicos: espacios, nulos, duplicados

        Args:
            df: DataFrame a limpiar

        Returns:
            DataFrame limpio
        """
        logger.info("Iniciando limpieza de datos")

        # Eliminar filas completamente vacías
        df = df.dropna(how='all')

        # Limpiar espacios en blanco de columnas de texto
        for col in df.select_dtypes(include=['object']).columns:
            df[col] = df[col].astype(str).str.strip()
            # Reemplazar valores vacíos o 'nan' por None
            df[col] = df[col].replace(['', 'nan', 'None'], None)

        # Eliminar duplicados completos
        initial_rows = len(df)
        df = df.drop_duplicates()
        removed_duplicates = initial_rows - len(df)

        if removed_duplicates > 0:
            logger.info(f"Eliminados {removed_duplicates} registros duplicados")

        logger.info(f"Limpieza completada: {len(df)} filas resultantes")
        return df

    def normalize_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Normaliza nombres de columnas

        Args:
            df: DataFrame con columnas a normalizar

        Returns:
            DataFrame con columnas normalizadas
        """
        logger.info("Normalizando nombres de columnas")

        # Normalizar nombres de columnas: sin espacios extras, sin caracteres especiales
        df.columns = df.columns.str.strip()
        df.columns = df.columns.str.replace(r'\s+', ' ', regex=True)

        return df

    def validate_and_normalize(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Valida y normaliza datos usando archivo de referencia

        Args:
            df: DataFrame a validar

        Returns:
            DataFrame validado y normalizado
        """
        if self.reference_data is None:
            logger.warning("No hay datos de referencia para validación")
            return df

        logger.info("Validando datos contra archivo de referencia")

        # Aquí se implementaría la lógica de validación específica
        # basada en el archivo de preguntas y respuestas válidas
        # Por ahora, retornamos el DataFrame sin cambios adicionales

        return df

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Ejecuta todo el pipeline de transformación

        Args:
            df: DataFrame a transformar

        Returns:
            DataFrame transformado
        """
        df = self.normalize_columns(df)
        df = self.clean_data(df)
        df = self.validate_and_normalize(df)

        return df


class S3Loader:
    """Maneja la carga de datos a S3"""

    def __init__(self, bucket_name: str):
        """
        Inicializa el loader

        Args:
            bucket_name: Nombre del bucket S3 destino
        """
        self.bucket_name = bucket_name

    def load_csv(self, df: pd.DataFrame, key: str) -> bool:
        """
        Carga DataFrame como CSV a S3

        Args:
            df: DataFrame a cargar
            key: Key (path) en S3

        Returns:
            True si la carga fue exitosa
        """
        try:
            logger.info(f"Cargando CSV a S3: s3://{self.bucket_name}/{key}")

            # Convertir DataFrame a CSV en memoria
            csv_buffer = BytesIO()
            df.to_csv(
                csv_buffer,
                index=False,
                encoding='utf-8-sig',  # UTF-8 con BOM para compatibilidad con Power BI
                sep=',',
                lineterminator='\n'
            )
            csv_buffer.seek(0)

            # Subir a S3
            s3_client.put_object(
                Bucket=self.bucket_name,
                Key=key,
                Body=csv_buffer.getvalue(),
                ContentType='text/csv',
                ContentEncoding='utf-8'
            )

            logger.info(f"CSV cargado exitosamente: {len(df)} filas")
            return True

        except ClientError as e:
            logger.error(f"Error cargando CSV a S3: {str(e)}")
            raise


def get_secret(secret_name: str) -> Dict:
    """
    Obtiene secreto de AWS Secrets Manager

    Args:
        secret_name: Nombre del secreto

    Returns:
        Secreto como diccionario
    """
    try:
        logger.info(f"Obteniendo secreto: {secret_name}")
        response = secrets_client.get_secret_value(SecretId=secret_name)
        secret = json.loads(response['SecretString'])
        return secret
    except ClientError as e:
        logger.error(f"Error obteniendo secreto: {str(e)}")
        raise


def load_reference_file_from_s3(bucket: str, key: str) -> pd.DataFrame:
    """
    Carga archivo de referencia desde S3

    Args:
        bucket: Nombre del bucket
        key: Key del archivo

    Returns:
        DataFrame con datos de referencia
    """
    try:
        logger.info(f"Cargando archivo de referencia: s3://{bucket}/{key}")
        response = s3_client.get_object(Bucket=bucket, Key=key)

        # Leer Excel desde bytes
        excel_data = response['Body'].read()
        df = pd.read_excel(BytesIO(excel_data))

        logger.info(f"Archivo de referencia cargado: {len(df)} filas")
        return df

    except ClientError as e:
        logger.error(f"Error cargando archivo de referencia: {str(e)}")
        raise


def lambda_handler(event, context):
    """
    Handler principal de Lambda

    Args:
        event: Evento de EventBridge
        context: Contexto de Lambda

    Returns:
        Respuesta con código de estado y mensaje
    """
    try:
        logger.info("Iniciando proceso ETL")
        logger.info(f"Event: {json.dumps(event)}")

        # Obtener variables de entorno
        secret_name = os.environ['GOOGLE_CREDENTIALS_SECRET']
        spreadsheet_id = os.environ['GOOGLE_SHEET_ID']
        sheet_range = os.environ.get('SHEET_RANGE', 'Sheet1')
        data_bucket = os.environ['DATA_BUCKET']
        output_key = os.environ.get('OUTPUT_KEY', 'comunidades_energeticas_procesado.csv')
        reference_bucket = os.environ.get('REFERENCE_BUCKET', data_bucket)
        reference_key = os.environ.get('REFERENCE_KEY', '')

        # 1. Obtener credenciales de Google
        google_credentials = get_secret(secret_name)

        # 2. Extraer datos de Google Sheets
        extractor = GoogleSheetsExtractor(google_credentials)
        raw_data = extractor.extract_sheet_data(spreadsheet_id, sheet_range)

        if raw_data.empty:
            logger.warning("No hay datos para procesar")
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'message': 'No hay datos para procesar',
                    'records_processed': 0
                })
            }

        # 3. Cargar archivo de referencia (opcional)
        reference_data = None
        if reference_key:
            try:
                reference_data = load_reference_file_from_s3(reference_bucket, reference_key)
            except Exception as e:
                logger.warning(f"No se pudo cargar archivo de referencia: {str(e)}")

        # 4. Transformar datos
        transformer = DataTransformer(reference_data)
        transformed_data = transformer.transform(raw_data)

        # 5. Cargar a S3
        loader = S3Loader(data_bucket)
        loader.load_csv(transformed_data, output_key)

        logger.info("Proceso ETL completado exitosamente")

        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'ETL ejecutado exitosamente',
                'records_processed': len(transformed_data),
                'output_location': f's3://{data_bucket}/{output_key}'
            })
        }

    except Exception as e:
        logger.error(f"Error en proceso ETL: {str(e)}", exc_info=True)
        return {
            'statusCode': 500,
            'body': json.dumps({
                'message': 'Error en proceso ETL',
                'error': str(e)
            })
        }
