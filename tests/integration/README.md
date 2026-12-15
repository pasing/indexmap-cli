# Integration tests

Tests marked `@pytest.mark.integration` run against a live GeoServer.
CI starts one in Docker; locally:

```bash
docker run -d --name musiva-geoserver -p 8080:8080 docker.osgeo.org/geoserver:2.27.2
export MUSIVA_SERVER_URL=http://localhost:8080/geoserver
export MUSIVA_SERVER_USER=admin MUSIVA_SERVER_PASSWORD=geoserver
uv run pytest -m integration
```
