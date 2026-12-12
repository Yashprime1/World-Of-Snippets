from aws_cdk import (
    CfnOutput,
    Stack,
    aws_ec2 as ec2,
    aws_eks as eks,
    aws_iam as iam,
)
from constructs import Construct


class BastionStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        vpc: ec2.IVpc,
        cluster: eks.Cluster,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        bastion_role = iam.Role(
            self,
            "BastionRole",
            assumed_by=iam.ServicePrincipal("ec2.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "AmazonSSMManagedInstanceCore"
                ),
            ],
        )

        # Allow `aws eks update-kubeconfig` from the bastion
        bastion_role.add_to_policy(
            iam.PolicyStatement(
                actions=["eks:DescribeCluster"],
                resources=[cluster.cluster_arn],
            )
        )

        bastion_sg = ec2.SecurityGroup(
            self,
            "BastionSecurityGroup",
            vpc=vpc,
            description="SSM-only bastion for private EKS access",
            allow_all_outbound=True,
        )

        # Allow HTTPS (443) from bastion to the private EKS control plane SG
        ec2.CfnSecurityGroupIngress(
            self,
            "AllowBastionToEksApi",
            group_id=cluster.cluster_security_group_id,
            ip_protocol="tcp",
            from_port=443,
            to_port=443,
            source_security_group_id=bastion_sg.security_group_id,
            description="Allow kubectl from SSM bastion",
        )

        # Pre-install kubectl (1.32 ARM64) and helm on boot
        user_data = ec2.UserData.for_linux()
        user_data.add_commands(
            "curl -sLO https://dl.k8s.io/release/v1.32.0/bin/linux/arm64/kubectl",
            "install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl",
            "rm -f kubectl",
            "curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash",
        )

        bastion = ec2.Instance(
            self,
            "EksBastion",
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS
            ),
            instance_type=ec2.InstanceType("t4g.micro"),
            machine_image=ec2.MachineImage.latest_amazon_linux2023(
                cpu_type=ec2.AmazonLinuxCpuType.ARM_64
            ),
            role=bastion_role,
            security_group=bastion_sg,
            user_data=user_data,
        )

        # Grant bastion IAM role cluster-admin via EKS Access Entry
        eks.AccessEntry(
            self,
            "BastionClusterAdminAccess",
            cluster=cluster,
            principal=bastion_role.role_arn,
            access_policies=[
                eks.AccessPolicy.from_access_policy_name(
                    "AmazonEKSClusterAdminPolicy",
                    access_scope_type=eks.AccessScopeType.CLUSTER,
                )
            ],
        )

        CfnOutput(self, "BastionInstanceId", value=bastion.instance_id)
