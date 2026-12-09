#!/usr/bin/env python3
import ipaddress
import json
import os
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen


PORKBUN_API_URL = "https://api.porkbun.com/api/json/v3"
PUBLIC_IP_URL = "https://api.ipify.org"


def api_request(path, payload):
    body = json.dumps(payload).encode("utf-8")
    request = Request(
        f"{PORKBUN_API_URL}/{path}",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=15) as response:
            response_body = response.read().decode("utf-8")
    except HTTPError as error:
        response_body = error.read().decode("utf-8", errors="replace")
        try:
            detail = json.loads(response_body)
        except json.JSONDecodeError:
            detail = response_body
        raise RuntimeError(
            f"Porkbun API HTTP {error.code} for {path}: {detail}"
        ) from error

    result = json.loads(response_body)
    if result.get("status") != "SUCCESS":
        raise RuntimeError(result)
    return result


def get_public_ip():
    url = os.environ.get("LOCAL_PUBLIC_IP_URL", PUBLIC_IP_URL)
    with urlopen(url, timeout=10) as response:
        public_ip = response.read().decode("ascii").strip()
    address = ipaddress.ip_address(public_ip)
    if address.version != 4:
        raise RuntimeError(f"Public IP is not IPv4: {public_ip}")
    return str(address)


def main():
    required = ("PORKBUN_API_KEY", "PORKBUN_SECRET_API_KEY", "PORKBUN_DOMAIN")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise RuntimeError(f"Missing environment variables: {', '.join(missing)}")

    domain = os.environ["PORKBUN_DOMAIN"].strip().rstrip(".")
    subdomain_value = os.environ.get("PORKBUN_SUBDOMAIN", "@,dub")
    subdomains = [
        subdomain.strip().rstrip(".") or "@"
        for subdomain in subdomain_value.split(",")
        if subdomain.strip()
    ]
    if not subdomains:
        subdomains = ["@"]
    public_ip = get_public_ip()
    credentials = {
        "apikey": os.environ["PORKBUN_API_KEY"],
        "secretapikey": os.environ["PORKBUN_SECRET_API_KEY"],
    }

    current = api_request(f"dns/retrieve/{domain}", credentials)
    records = current.get("records", [])

    for subdomain in subdomains:
        if subdomain == "@":
            names = ("@", domain)
            apex_record_name = ""
            fqdn = domain
        else:
            names = (subdomain, f"{subdomain}.{domain}")
            apex_record_name = subdomain
            fqdn = f"{subdomain}.{domain}"

        matching_records = [
            record
            for record in records
            if record.get("type") == "A" and record.get("name") in names
        ]

        if any(record.get("content") == public_ip for record in matching_records):
            print(f"Porkbun A record for {fqdn} already points to {public_ip}")
            continue

        payload = {
            **credentials,
            "name": apex_record_name,
            "type": "A",
            "content": public_ip,
            "ttl": os.environ.get("PORKBUN_TTL", "600"),
            "prio": "0",
        }

        if matching_records:
            record_id = matching_records[0]["id"]
            result = api_request(f"dns/edit/{domain}/{record_id}", payload)
        else:
            result = api_request(f"dns/create/{domain}", payload)

        print(f"Updated Porkbun A record for {fqdn} to {public_ip}: {result['status']}")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Porkbun DNS update failed: {error}", file=sys.stderr)
        raise
