"""HTTPS ECS/RDS deployment, synthesized without account-specific lookups."""

from pathlib import Path
import aws_cdk as cdk
from aws_cdk import aws_ec2 as ec2, aws_ecs as ecs, aws_ecr_assets as assets
from aws_cdk import aws_elasticloadbalancingv2 as elb, aws_rds as rds
from aws_cdk import aws_secretsmanager as sm, aws_logs as logs, aws_efs as efs
from constructs import Construct

ROOT = Path(__file__).resolve().parents[2]


class AnalystStack(cdk.Stack):
    def __init__(self, scope: Construct, name: str, **kwargs):
        super().__init__(scope, name, **kwargs)
        certificate = cdk.CfnParameter(
            self, "CertificateArn", description="ACM certificate in this region for your DNS hostname"
        )
        vpc = ec2.Vpc(self, "Network", max_azs=2, nat_gateways=1)
        group = ec2.SecurityGroup(self, "ServiceNetwork", vpc=vpc)
        db = rds.DatabaseInstance(
            self,
            "Database",
            engine=rds.DatabaseInstanceEngine.postgres(version=rds.PostgresEngineVersion.VER_16),
            vpc=vpc,
            database_name="insight",
            instance_type=ec2.InstanceType("t4g.micro"),
            allocated_storage=20,
            storage_encrypted=True,
            publicly_accessible=False,
            credentials=rds.Credentials.from_generated_secret("insightadmin"),
            removal_policy=cdk.RemovalPolicy.DESTROY,
            delete_automated_backups=True,
        )
        db.connections.allow_default_port_from(group)
        volume = efs.FileSystem(
            self, "ModelFiles", vpc=vpc, encrypted=True, removal_policy=cdk.RemovalPolicy.DESTROY
        )
        volume.connections.allow_default_port_from(group)
        cluster = ecs.Cluster(self, "Compute", vpc=vpc)
        task = ecs.FargateTaskDefinition(self, "Runtime", cpu=2048, memory_limit_mib=8192)
        task.add_volume(
            name="models",
            efs_volume_configuration=ecs.EfsVolumeConfiguration(
                file_system_id=volume.file_system_id, transit_encryption="ENABLED"
            ),
        )
        logfile = logs.LogGroup(
            self, "Logs", retention=logs.RetentionDays.ONE_WEEK, removal_policy=cdk.RemovalPolicy.DESTROY
        )
        log = ecs.LogDrivers.aws_logs(stream_prefix="insight", log_group=logfile)
        ignore = [
            ".git",
            "infra/aws/cdk.out",
            "infra/aws/cdk.out/**",
            ".env",
            "data",
            "frontend/node_modules",
            "frontend/dist",
            "**/__pycache__",
            ".mypy_cache",
            ".pytest_cache",
            ".ruff_cache",
        ]
        api_image = ecs.ContainerImage.from_asset(
            str(ROOT), file="backend/Dockerfile", exclude=ignore, platform=assets.Platform.LINUX_AMD64
        )
        web_image = ecs.ContainerImage.from_asset(
            str(ROOT / "frontend"), exclude=["dist", "node_modules"], platform=assets.Platform.LINUX_AMD64
        )

        def secret(label):
            return sm.Secret(
                self, label, generate_secret_string=sm.SecretStringGenerator(exclude_punctuation=True)
            )

        api_key, writer, reader = (secret(x) for x in ("WorkspaceKey", "Writer", "Reader"))
        endpoint = db.db_instance_endpoint_address
        env = dict(
            DB_HOST=endpoint,
            OLLAMA_URL="http://127.0.0.1:11434",
            LLM_MODEL="qwen2.5:1.5b",
            EMBEDDING_MODEL="all-minilm",
            MCP_URL="http://127.0.0.1:8001/mcp",
        )
        credentials = {
            k: ecs.Secret.from_secrets_manager(s)
            for k, s in [("API_KEY", api_key), ("APP_PASSWORD", writer), ("READER_PASSWORD", reader)]
        }
        # Separate initialization task. The serving task never receives the RDS administrator password.
        init_task = ecs.FargateTaskDefinition(self, "InitTask", cpu=256, memory_limit_mib=512)
        init_task.add_container(
            "Bootstrap",
            image=api_image,
            logging=log,
            command=["python", "-m", "app.db.bootstrap"],
            environment={"DB_HOST": endpoint},
            secrets={
                **credentials,
                "DB_ADMIN": ecs.Secret.from_secrets_manager(db.secret, "username"),
                "DB_ADMIN_PASSWORD": ecs.Secret.from_secrets_manager(db.secret, "password"),
            },
        )
        ollama = task.add_container(
            "Ollama", image=ecs.ContainerImage.from_registry("ollama/ollama"), logging=log
        )
        ollama.add_mount_points(
            ecs.MountPoint(container_path="/root/.ollama", source_volume="models", read_only=False)
        )
        pull = task.add_container(
            "Download",
            image=ecs.ContainerImage.from_registry("ollama/ollama"),
            essential=False,
            logging=log,
            environment=env,
            entry_point=["sh", "-ec"],
            command=[
                'until ollama list; do sleep 2; done; ollama pull "$LLM_MODEL"; ollama pull "$EMBEDDING_MODEL"'
            ],
        )
        for label, command in [
            ("Api", ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]),
            ("Mcp", ["python", "-m", "mcp_server.server"]),
        ]:
            container = task.add_container(
                label,
                image=api_image,
                logging=log,
                command=command,
                environment=env,
                secrets=credentials,
                start_timeout=cdk.Duration.seconds(120),
            )
            container.add_container_dependencies(
                ecs.ContainerDependency(container=pull, condition=ecs.ContainerDependencyCondition.SUCCESS)
            )
        web = task.add_container(
            "Web",
            image=web_image,
            logging=log,
            environment={"API_UPSTREAM": "127.0.0.1:8000"},
            port_mappings=[ecs.PortMapping(container_port=80)],
        )
        service = ecs.FargateService(
            self,
            "Service",
            cluster=cluster,
            task_definition=task,
            desired_count=1,
            security_groups=[group],
            health_check_grace_period=cdk.Duration.minutes(15),
        )
        lb = elb.ApplicationLoadBalancer(self, "Gateway", vpc=vpc, internet_facing=True)
        listener = lb.add_listener(
            "Https", port=443, certificates=[elb.ListenerCertificate.from_arn(certificate.value_as_string)]
        )
        listener.add_targets(
            "WebTarget",
            port=80,
            targets=[service.load_balancer_target(container_name=web.container_name, container_port=80)],
            health_check=elb.HealthCheck(path="/"),
        )
        for k, v in {
            "LoadBalancer": lb.load_balancer_dns_name,
            "WorkspaceKeyArn": api_key.secret_arn,
            "Cluster": cluster.cluster_name,
            "InitTaskArn": init_task.task_definition_arn,
            "Group": group.security_group_id,
            "Subnets": ",".join(s.subnet_id for s in vpc.private_subnets),
        }.items():
            cdk.CfnOutput(self, k, value=v)


app = cdk.App()
AnalystStack(app, "InsightAgent")
app.synth()
