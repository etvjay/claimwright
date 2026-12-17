# The broker-only image: the standard library, this repository's broker, and one runner.
#
# The base is pinned by digest, not tag, because everything below it is a claim about what the
# worker could reach. Rebuild it deliberately, not by pulling.
FROM python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/broker

COPY broker_runner.py /broker/broker_runner.py
COPY realm/ /broker/realm/

USER nobody
WORKDIR /work
ENTRYPOINT ["python", "/broker/broker_runner.py"]
