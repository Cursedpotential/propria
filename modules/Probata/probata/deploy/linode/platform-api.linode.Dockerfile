FROM platform-api:gdrive-primary-20261211 AS static_donor
FROM platform-api:sbv-groups-6fa179d27
COPY --from=static_donor /app/static/ /app/static/
COPY modules/Consignatio/ContainerStudio/src/propria_containerkit/ /usr/local/lib/python3.12/site-packages/propria_containerkit/
COPY modules/Consignatio/Intake/backend/src/casebible_index/ /usr/local/lib/python3.12/site-packages/casebible_index/
COPY modules/Probata/probata/server/ /app/server/
COPY modules/Probata/probata/modules/workbench/api/app/ /app/modules/workbench/api/app/
