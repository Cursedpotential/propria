"""Stream SMS Backup & Restore XML from B2 into the in-memory thread projection."""

import json
from contextlib import closing

import boto3
from lxml import etree

TEMPLATE = "sms_xml_threads"


class ThreadProjection:
    """Keep the backup header and thread fields during XML recovery."""

    def __init__(self, writer):
        self.writer = writer
        self.elements = []
        self.head = None
        self.message = None
        self.addresses = []

    def start(self, tag, attrs):
        self.elements.append(tag)
        if self.elements == ["smses"]:
            self.head = dict(attrs)
        elif len(self.elements) == 2 and self.elements[0] == "smses" and tag in {"sms", "mms"}:
            self.message = {field: attrs[field] for field in ("address", "contact_name", "date") if field in attrs}
            self.message["kind"] = tag
            self.addresses = []
        elif self.message is not None and self.elements == ["smses", "mms", "addrs", "addr"]:
            if address := attrs.get("address"):
                self.addresses.append(address)

    def end(self, _tag):
        if len(self.elements) == 2 and self.message is not None:
            self.message["addrs"] = json.dumps(self.addresses)
            self.writer.write(etree.Element("message", self.message))
            self.message = None
        self.elements.pop()

    def close(self):
        if self.head is None:
            raise ValueError("SMS backup must have an smses root")
        self.writer.write(etree.Element("head", self.head))


def project(source_url, credentials, output, *, version_id=None):
    """Read a B2 stream once and write only the thread metadata to a file-like object."""
    bucket, _, key = source_url.removeprefix("s3://").partition("/")
    if bucket not in credentials["buckets"] or not key:
        raise ValueError("SMS source is outside the configured object-store buckets")
    with closing(boto3.client(
        "s3",
        endpoint_url=credentials["endpoint_url"],
        region_name=credentials["region"],
        aws_access_key_id=credentials["access_key_id"],
        aws_secret_access_key=credentials["secret_access_key"],
    )) as client:
        request = {"Bucket": bucket, "Key": key}
        if version_id is not None:
            request["VersionId"] = version_id
        source = client.get_object(**request)
        with closing(source["Body"]) as body, etree.xmlfile(output, encoding="utf-8") as writer:
            if version_id is not None and source.get("VersionId") != version_id:
                raise ValueError("B2 returned a different repaired SMS version")
            with writer.element("smses"):
                parser = etree.XMLParser(
                    target=ThreadProjection(writer), recover=version_id is None, huge_tree=True,
                    resolve_entities=False, no_network=True,
                )
                etree.parse(body, parser)
