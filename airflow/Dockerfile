FROM python:3.12-slim

# Set environment variables
ENV AIRFLOW_HOME=/opt/airflow
ENV AIRFLOW_VERSION=2.10.3
ENV PYTHON_VERSION=3.12
ENV CONSTRAINT_URL="https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-${PYTHON_VERSION}.txt"

# Install system dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        build-essential \
        curl \
        git \
        libpq-dev \
        poppler-utils \
        tesseract-ocr \
        && rm -rf /var/lib/apt/lists/*

# Create airflow user with UID/GID 50000 for cross-platform compatibility
RUN groupadd -r -g 50000 airflow && useradd -r -u 50000 -g airflow -d ${AIRFLOW_HOME} -s /bin/bash airflow

# Create airflow directories with proper ownership
RUN mkdir -p ${AIRFLOW_HOME} && \
    mkdir -p ${AIRFLOW_HOME}/dags && \
    mkdir -p ${AIRFLOW_HOME}/logs && \
    mkdir -p ${AIRFLOW_HOME}/plugins && \
    chown -R 50000:50000 ${AIRFLOW_HOME} && \
    chmod -R 755 ${AIRFLOW_HOME}

# Install Airflow with PostgreSQL support
RUN pip install --no-cache-dir \
    "apache-airflow[postgres]==${AIRFLOW_VERSION}" \
    --constraint "${CONSTRAINT_URL}" \
    psycopg2-binary

# Copy requirements and install project dependencies.
# Docling otherwise installs the default Linux PyTorch wheel, which downloads
# several gigabytes of NVIDIA CUDA libraries. CPU wheels are enough to parse PDFs.
COPY requirements-airflow.txt /tmp/requirements-airflow.txt
RUN --mount=type=cache,target=/root/.cache/pip \
    sh -c 'pip install --default-timeout=300 torch --index-url https://download.pytorch.org/whl/cpu \
    && python -c "import importlib.metadata as m; open(\"/tmp/torch-constraint.txt\",\"w\").write(\"torch==%s\\n\" % m.version(\"torch\"))" \
    && i=1; while [ "$i" -le 5 ]; do \
      pip install --default-timeout=300 --upgrade-strategy only-if-needed -c /tmp/torch-constraint.txt -r /tmp/requirements-airflow.txt && exit 0; \
      echo "pip attempt $i failed"; i=$((i+1)); sleep 20; \
    done; exit 1'

# Copy and set up entrypoint script
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# Switch to airflow user and set working directory
USER airflow
WORKDIR ${AIRFLOW_HOME}

# Expose port
EXPOSE 8080

CMD ["/entrypoint.sh"]