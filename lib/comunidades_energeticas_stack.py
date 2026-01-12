"""
Stack CDK para ETL de Comunidades Energéticas
Define toda la infraestructura serverless en AWS
"""
from aws_cdk import (
    Stack,
    Duration,
    RemovalPolicy,
    aws_lambda as _lambda,
    aws_s3 as s3,
    aws_iam as iam,
    aws_secretsmanager as secretsmanager,
    aws_scheduler as scheduler,
    aws_logs as logs,
)
from constructs import Construct
import os


class ComunidadesEnergeticasStack(Stack):
    """Stack principal que define toda la infraestructura ETL"""

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # ========================================
        # 1. S3 BUCKETS
        # ========================================

        # Bucket para datos procesados (output CSV)
        self.data_bucket = s3.Bucket(
            self, "DataBucket",
            bucket_name="comunidades-energeticas-data",
            versioned=True,
            encryption=s3.BucketEncryption.S3_MANAGED,
            block_public_access=s3.BlockPublicAccess(
                block_public_acls=False,
                block_public_policy=False,
                ignore_public_acls=False,
                restrict_public_buckets=False
            ),
            public_read_access=True,
            removal_policy=RemovalPolicy.RETAIN,
            auto_delete_objects=False,
            lifecycle_rules=[
                s3.LifecycleRule(
                    id="DeleteOldVersions",
                    noncurrent_version_expiration=Duration.days(90),
                    enabled=True
                )
            ]
        )

        # Bucket para assets (código, archivos de referencia, configuración)
        self.assets_bucket = s3.Bucket(
            self, "AssetsBucket",
            bucket_name="comunidades-energeticas-assets",
            versioned=True,
            encryption=s3.BucketEncryption.S3_MANAGED,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            removal_policy=RemovalPolicy.RETAIN,
            auto_delete_objects=False
        )

        # ========================================
        # 2. SECRETS MANAGER
        # ========================================

        # Secret para credenciales de Google Service Account
        # NOTA: Debes crear este secret manualmente o actualizarlo después del deploy
        self.google_credentials_secret = secretsmanager.Secret(
            self, "GoogleCredentialsSecret",
            secret_name="comunidades-energeticas/google-credentials",
            description="Credenciales de Google Service Account para acceder a Google Sheets API",
            removal_policy=RemovalPolicy.RETAIN
        )

        # ========================================
        # 3. IAM ROLE PARA LAMBDA
        # ========================================

        lambda_role = iam.Role(
            self, "ETLLambdaRole",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
            description="Rol para la función Lambda ETL de Comunidades Energéticas",
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "service-role/AWSLambdaBasicExecutionRole"
                )
            ]
        )

        # Permisos S3 para leer del bucket de assets
        self.assets_bucket.grant_read(lambda_role)

        # Permisos S3 para escribir en el bucket de datos
        self.data_bucket.grant_write(lambda_role)

        # Permisos para leer el secret
        self.google_credentials_secret.grant_read(lambda_role)

        # ========================================
        # 4. LAMBDA FUNCTION
        # ========================================

        # Lambda Layer para dependencias (Google API, pandas, etc.)
        # Nota: Las dependencias deben estar pre-empaquetadas en lambda/layers/python/python/
        lambda_layer = _lambda.LayerVersion(
            self, "ETLDependenciesLayer",
            code=_lambda.Code.from_asset("lambda/layers/python"),
            compatible_runtimes=[_lambda.Runtime.PYTHON_3_11],
            description="Dependencias para ETL: Google API, pandas, openpyxl"
        )

        # Función Lambda ETL
        self.etl_function = _lambda.Function(
            self, "ETLFunction",
            function_name="comunidades-energeticas-etl",
            description="Función ETL que extrae datos de Google Sheets, transforma y carga a S3",
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler="lambda_function.lambda_handler",
            code=_lambda.Code.from_asset("lambda/etl_function"),
            role=lambda_role,
            timeout=Duration.minutes(5),
            memory_size=512,
            layers=[lambda_layer],
            environment={
                "GOOGLE_CREDENTIALS_SECRET": self.google_credentials_secret.secret_name,
                "GOOGLE_SHEET_ID": os.getenv("GOOGLE_SHEET_ID", ""),
                "SHEET_RANGE": os.getenv("SHEET_RANGE", "Sheet1"),
                "DATA_BUCKET": self.data_bucket.bucket_name,
                "OUTPUT_KEY": "comunidades_energeticas_procesado.csv",
                "REFERENCE_BUCKET": self.assets_bucket.bucket_name,
                "REFERENCE_KEY": "reference_files/Preguntas_Módulo_CaracterizaciónComunidades.xlsx"
            },
            log_retention=logs.RetentionDays.ONE_MONTH,
            retry_attempts=2
        )

        # ========================================
        # 5. EVENTBRIDGE SCHEDULER
        # ========================================

        # Rol para EventBridge Scheduler
        scheduler_role = iam.Role(
            self, "SchedulerRole",
            assumed_by=iam.ServicePrincipal("scheduler.amazonaws.com"),
            description="Rol para EventBridge Scheduler que invoca Lambda ETL"
        )

        # Permiso para invocar la Lambda
        self.etl_function.grant_invoke(scheduler_role)

        # Schedule: Ejecutar los lunes a las 7:00 AM UTC
        etl_schedule = scheduler.CfnSchedule(
            self, "ETLSchedule",
            name="comunidades-energeticas-weekly-etl",
            description="Ejecuta ETL los lunes a las 7:00 AM UTC",
            flexible_time_window=scheduler.CfnSchedule.FlexibleTimeWindowProperty(
                mode="OFF"
            ),
            schedule_expression="cron(0 7 ? * MON *)",  # 7:00 AM UTC los lunes
            schedule_expression_timezone="UTC",
            target=scheduler.CfnSchedule.TargetProperty(
                arn=self.etl_function.function_arn,
                role_arn=scheduler_role.role_arn,
                retry_policy=scheduler.CfnSchedule.RetryPolicyProperty(
                    maximum_retry_attempts=2,
                    maximum_event_age_in_seconds=3600
                ),
                input="{}"
            ),
            state="ENABLED"
        )

        # ========================================
        # 6. OUTPUTS (para referencia post-deploy)
        # ========================================

        from aws_cdk import CfnOutput

        CfnOutput(
            self, "DataBucketName",
            value=self.data_bucket.bucket_name,
            description="Bucket donde se almacena el CSV procesado",
            export_name="ComunidadesEnergeticas-DataBucket"
        )

        CfnOutput(
            self, "AssetsBucketName",
            value=self.assets_bucket.bucket_name,
            description="Bucket para archivos de referencia y assets",
            export_name="ComunidadesEnergeticas-AssetsBucket"
        )

        CfnOutput(
            self, "ETLFunctionArn",
            value=self.etl_function.function_arn,
            description="ARN de la función Lambda ETL",
            export_name="ComunidadesEnergeticas-ETLFunctionArn"
        )

        CfnOutput(
            self, "SecretName",
            value=self.google_credentials_secret.secret_name,
            description="Nombre del secret para credenciales de Google",
            export_name="ComunidadesEnergeticas-GoogleSecretName"
        )

        CfnOutput(
            self, "OutputCSVPath",
            value=f"s3://{self.data_bucket.bucket_name}/comunidades_energeticas_procesado.csv",
            description="Ubicación del CSV procesado para Power BI",
            export_name="ComunidadesEnergeticas-OutputCSV"
        )
