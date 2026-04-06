# ==============================================================================
# Project Starlink — Dockerfile
# Isaac Sim 5.1.0 + ROS 2 Humble + Pegasus v5.1.0
# ==============================================================================
# Base: NVIDIA Isaac Sim 5.1.0 NGC container (Ubuntu 22.04, Python 3.11, Kit 107.3)
# Runtime: Docker Engine in WSL2 with nvidia-container-toolkit (NOT Docker Desktop)
# GPU: RTX 4090 (NVIDIA Driver 581.95+)
# ==============================================================================
FROM nvcr.io/nvidia/isaac-sim:5.1.0

LABEL maintainer="Mel Torres <mel@helioviews.ai>"
LABEL description="Project Starlink: Autonomous drone fleet for data center thermal monitoring"
LABEL version="0.1.0"

# Avoid interactive prompts during package installation
ENV DEBIAN_FRONTEND=noninteractive

# ==============================================================================
# System Dependencies
# ==============================================================================
USER root
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    curl \
    wget \
    vim \
    tree \
    software-properties-common \
    locales \
    gnupg2 \
    lsb-release \
    python3-pip \
    && locale-gen en_US en_US.UTF-8 \
    && update-locale LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8 \
    && rm -rf /var/lib/apt/lists/*

ENV LANG=en_US.UTF-8

# ==============================================================================
# ROS 2 Humble Hawksbill
# ==============================================================================
# Add ROS 2 apt repository
RUN curl -sSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key \
    -o /usr/share/keyrings/ros-archive-keyring.gpg \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] \
    http://packages.ros.org/ros2/ubuntu $(. /etc/os-release && echo $UBUNTU_CODENAME) main" \
    | tee /etc/apt/sources.list.d/ros2.list > /dev/null

RUN apt-get update && apt-get install -y --no-install-recommends \
    ros-jazzy-ros-base \
    ros-jazzy-rmw-fastrtps-cpp \
    ros-jazzy-geometry-msgs \
    ros-jazzy-sensor-msgs \
    ros-jazzy-nav-msgs \
    ros-jazzy-std-msgs \
    ros-jazzy-tf2-ros \
    ros-jazzy-tf2-msgs \
    python3-colcon-common-extensions \
    && rm -rf /var/lib/apt/lists/*

# ROS 2 environment
ENV ROS_DISTRO=jazzy
ENV RMW_IMPLEMENTATION=rmw_fastrtps_cpp
ENV ROS_DOMAIN_ID=0

# ==============================================================================
# Python Dependencies
# ==============================================================================
COPY requirements.txt /tmp/requirements.txt
RUN pip3 install --no-cache-dir --break-system-packages --ignore-installed -r /tmp/requirements.txt

# ==============================================================================
# Pegasus Simulator v5.1.0 (installed from local submodule mount)
# ==============================================================================
# Pegasus is installed at runtime via volume mount to enable development iteration:
#   docker compose run starlink bash -c "cd deps/pegasus && pip3 install -e ."
# This avoids baking the submodule into the image layer.

# ==============================================================================
# Project Layout
# ==============================================================================
WORKDIR /workspace/starlink
COPY . .

# Source ROS 2 in every shell
RUN echo "source /opt/ros/jazzy/setup.bash" >> /root/.bashrc \
    && echo "export RMW_IMPLEMENTATION=rmw_fastrtps_cpp" >> /root/.bashrc \
    && echo "export ROS_DOMAIN_ID=0" >> /root/.bashrc

# ==============================================================================
# Entrypoint
# ==============================================================================
ENTRYPOINT ["/bin/bash", "-c"]
CMD ["source /opt/ros/jazzy/setup.bash && bash"]
