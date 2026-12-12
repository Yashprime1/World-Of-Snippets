#!/usr/bin/env python3
import os
import aws_cdk as cdk
from infrastructure.network_stack import NetworkStack
from infrastructure.eks_control_plane_stack import EksControlPlaneStack
from infrastructure.bastion_stack import BastionStack

app = cdk.App()
env = cdk.Environment(
    account=os.getenv("CDK_DEFAULT_ACCOUNT"),
    region=os.getenv("CDK_DEFAULT_REGION"),
)

network = NetworkStack(app, "NetworkStack", env=env)

eks_stack = EksControlPlaneStack(
    app,
    "EksControlPlaneStack",
    vpc=network.vpc,  # the VPC created by NetworkStack
    admin_role_arn="arn:aws:iam::736548753645:role/aws-reserved/sso.amazonaws.com/AWSReservedSSO_AWSAdministratorAccess_6abcab5d26a0724b",
    env=env,
)

BastionStack(
    app,
    "BastionStack",
    vpc=network.vpc,
    cluster=eks_stack.cluster,
    env=env,
)

app.synth()