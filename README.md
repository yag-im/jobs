# Asynchronous Jobs

This service periodically executes various jobs, such as trimming long-inactive and orphaned sessions on the jukebox
nodes, scaling jukebox nodes cluster etc.

## Development

### Prerequisite

The following devcontainer should be up and running (exposed on the host at port 8090):

    yagsvc

### Configuration

Settings are read from environment variables prefixed with `APP_` (see `jobs/settings.py`):

| Variable                       | Default  | Description                      |
|--------------------------------|----------|----------------------------------|
| `APP_YAGSVC_URL`               | required | yagsvc base URL                  |
| `APP_ENABLE_CLUSTER_SYNC_JOB`  | `false`  | enable jukebox cluster sync job  |
| `APP_ENABLE_CLUSTER_SCALE_JOB` | `false`  | enable jukebox cluster scale job |
| `APP_ENABLE_SESSIONS_TRIM_JOB` | `false`  | enable sessions trim job         |
| `APP_LOG_FORMAT`               | `json`   | `json` or `console` (colored)    |

Then simply open this project in any IDE that supports devcontainers (VSCode is recommended).
