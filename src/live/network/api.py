"""Check the configured service without sending credentials or diagnostics."""
import http.client
import socket
import ssl
from urllib.parse import urlsplit


def check_api(url):
    endpoint = urlsplit(url)
    connection = (http.client.HTTPSConnection if endpoint.scheme == "https"
                  else http.client.HTTPConnection)
    client = connection(endpoint.hostname, endpoint.port, timeout=6)
    print(f"Checking {endpoint.netloc} without an API key...")
    try:
        # A POST-only API may reject HEAD. Any HTTP reply proves reachability.
        client.request("HEAD", endpoint.path or "/")
        status = client.getresponse().status
    except socket.gaierror:
        print("DNS lookup failed. Check the connection and DNS servers.")
    except ssl.SSLError:
        print("TLS failed. Check the clock and the server certificate.")
    except TimeoutError:
        print("API connection timed out. Check the route and firewall.")
    except (OSError, http.client.HTTPException):
        print("Cannot reach the API. Check the network, address and port.")
    else:
        print(f"Server reachable (HTTP {status}). Key and model not tested.")
        return True
    finally:
        client.close()
    return False
