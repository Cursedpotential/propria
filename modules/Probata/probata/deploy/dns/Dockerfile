FROM coredns/coredns:1.12.0
COPY Corefile /Corefile
COPY int.mitechconsult.com.zone /int.mitechconsult.com.zone
COPY zones /zones
COPY certs /certs
CMD ["-conf", "/Corefile"]
