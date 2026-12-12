from aws_cdk import (
    RemovalPolicy,
    Stack,
    aws_ec2 as ec2,
    aws_eks as eks,
    aws_kms as kms,
)
from aws_cdk.lambda_layer_kubectl_v32 import KubectlV32Layer
from constructs import Construct

class EksControlPlaneStack(Stack):

    def __init__(self, scope: Construct, construct_id: str,*,vpc: ec2.IVpc,admin_role_arn: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        secrets_key = kms.Key(
            self,
            "EksSecretsKey",
            enable_key_rotation=True,
            removal_policy=RemovalPolicy.RETAIN,
        )

        self.cluster = eks.Cluster(
            self,
            "ProdEksCluster",
            cluster_name="prod-eks",
            version=eks.KubernetesVersion.V1_32,
            kubectl_layer=KubectlV32Layer(self, "KubectlLayer"),
            vpc=vpc,
            vpc_subnets=[ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS)],
            endpoint_access=eks.EndpointAccess.PRIVATE,  # or PUBLIC_AND_PRIVATE
            authentication_mode=eks.AuthenticationMode.API,
            secrets_encryption_key=secrets_key,
            default_capacity=0,  # Manage node groups explicitly below
            cluster_logging=[
                eks.ClusterLoggingTypes.API,
                eks.ClusterLoggingTypes.AUDIT,
                eks.ClusterLoggingTypes.AUTHENTICATOR,
                eks.ClusterLoggingTypes.CONTROLLER_MANAGER,
                eks.ClusterLoggingTypes.SCHEDULER,
            ],
        )

        self.cluster.grant_access(
            "AdminAccess",
            principal=admin_role_arn,
            access_policies=[
                eks.AccessPolicy.from_access_policy_name(
                    "AmazonEKSClusterAdminPolicy",
                    access_scope_type=eks.AccessScopeType.CLUSTER,
                )
            ],
        )

        self.cluster.add_nodegroup_capacity(
            "SystemNodes",
            instance_types=[ec2.InstanceType("m6i.large")],
            min_size=2,
            desired_size=2,
            max_size=4,
            subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS),
            taints=[
                eks.TaintSpec(
                    key="CriticalAddonsOnly",
                    value="true",
                    effect=eks.TaintEffect.NO_SCHEDULE,
                )
            ],
        )

        self.cluster.add_nodegroup_capacity(
            "AppNodes",
            instance_types=[ec2.InstanceType("m6i.xlarge")],
            min_size=3,
            desired_size=3,
            max_size=10,
            subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS),
        )