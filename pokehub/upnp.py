"""Best-effort UPnP port forwarding (SSDP + AddPortMapping). Never raises, never blocks longer than the timeout."""
import re, socket, urllib.parse, urllib.request

SSDP = ("239.255.255.250", 1900)
SEARCH = ("M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\nMX: 2\r\n"
          "ST: urn:schemas-upnp-org:device:InternetGatewayDevice:1\r\n\r\n").encode()
SERVICES = ("urn:schemas-upnp-org:service:WANIPConnection:1", "urn:schemas-upnp-org:service:WANIPConnection:2", "urn:schemas-upnp-org:service:WANPPPConnection:1")
OK, NEED = "UPnP opened port", "Port forward needed if over internet"


def parse_location(resp):
    m = re.search(rb"(?im)^location:\s*(\S+)", resp); return m.group(1).decode() if m else None


def parse_control(xml, base):
    """-> (control_url, service_type) of the WAN connection service in a device description."""
    for svc in re.findall(r"<service>(.*?)</service>", xml, re.S):
        st = re.search(r"<serviceType>(.*?)</serviceType>", svc); cu = re.search(r"<controlURL>(.*?)</controlURL>", svc)
        if st and cu and st.group(1).strip() in SERVICES: return urllib.parse.urljoin(base, cu.group(1).strip()), st.group(1).strip()
    return None


def soap_add(port, proto, lan_ip, service, desc="PokeHub co-op"):
    return ('<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">'
            f'<s:Body><u:AddPortMapping xmlns:u="{service}"><NewRemoteHost></NewRemoteHost><NewExternalPort>{port}</NewExternalPort>'
            f'<NewProtocol>{proto}</NewProtocol><NewInternalPort>{port}</NewInternalPort><NewInternalClient>{lan_ip}</NewInternalClient>'
            f'<NewEnabled>1</NewEnabled><NewPortMappingDescription>{desc}</NewPortMappingDescription><NewLeaseDuration>0</NewLeaseDuration>'
            '</u:AddPortMapping></s:Body></s:Envelope>')


def open_port(port, lan_ip, protos=("UDP",), timeout=2.0):
    """-> (ok, message)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.settimeout(timeout); s.sendto(SEARCH, SSDP)
        loc = parse_location(s.recvfrom(4096)[0]); s.close()
        if not loc: return False, NEED
        ctl = parse_control(urllib.request.urlopen(loc, timeout=timeout).read().decode("utf-8", "replace"), loc)
        if not ctl: return False, NEED
        for proto in protos:
            req = urllib.request.Request(ctl[0], data=soap_add(port, proto, lan_ip, ctl[1]).encode(), method="POST",
                                         headers={"Content-Type": 'text/xml; charset="utf-8"', "SOAPAction": f'"{ctl[1]}#AddPortMapping"'})
            urllib.request.urlopen(req, timeout=timeout).read()
        return True, OK
    except Exception:
        return False, NEED
