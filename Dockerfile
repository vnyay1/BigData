ARG IMAGE_REGISTRY=public.ecr.aws/docker/library
FROM ${IMAGE_REGISTRY}/node:22-alpine AS charts
WORKDIR /vendor
RUN npm install --no-audit --no-fund --ignore-scripts chart.js@4.4.8 cytoscape@3.31.0 \
    && mkdir /assets \
    && cp node_modules/chart.js/dist/chart.umd.js node_modules/cytoscape/dist/cytoscape.min.js /assets/ \
    && cp node_modules/chart.js/LICENSE* /assets/chart.LICENSE \
    && cp node_modules/cytoscape/LICENSE* /assets/cytoscape.LICENSE

FROM ${IMAGE_REGISTRY}/python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home app
COPY . .
COPY --from=charts /assets/ /app/static/vendor/
RUN mkdir -p /state /exports /app/public && chown app:app /state /exports /app/public
USER app
CMD ["sh", "docker/start.sh"]
