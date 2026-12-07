FROM golang:1.26-bookworm AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY main.go ./
COPY skills ./skills
RUN CGO_ENABLED=0 go build -trimpath -o /out/think .

FROM python:3.12-slim-bookworm
WORKDIR /app
RUN pip install --no-cache-dir 'surrealdb[embedded]==3.0.0'
COPY --from=build /out/think /usr/local/bin/think
COPY store.py ./
COPY skills ./skills
ENV THINK_DATABASE_PATH=/data/think.skv TSNET_STATE_DIR=/data/tsnet
VOLUME ["/data"]
ENTRYPOINT ["/usr/local/bin/think"]
