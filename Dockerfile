# Project Starlink — Isaac Sim 5.1.0 + Pegasus v5.1.0
# Base: NVIDIA Isaac Sim NGC container
FROM nvcr.io/nvidia/isaac-sim:5.1.0

LABEL maintainer="Mel Torres <mel@helioviews.ai>"
LABEL description="Project Starlink: Autonomous drone fleet for data center thermal monitoring"

# System dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Python dependencies
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# Copy project
WORKDIR /workspace/starlink
COPY . .

# Pegasus submodule (installed in editable mode)
# RUN cd deps/pegasus && pip install -e .

CMD ["bash"]
