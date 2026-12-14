import pytest
from scapy.all import ARP, ICMP, IP, TCP, UDP, Raw

from flowray.capture import Packet, parse


@pytest.mark.parametrize("layer", [TCP, UDP])
def test_metadata(layer):
    frame = IP(src="192.0.2.1", dst="192.0.2.2") / layer(sport=123, dport=456)
    # The expected packet expresses 1.25 seconds as 1,250,000 microseconds.
    frame.time = 1.25
    assert parse(frame) == Packet(1250000, layer.__name__,
                                  ("192.0.2.1", 123), ("192.0.2.2", 456))


@pytest.mark.parametrize("frame", [
    ARP(), IP()/ICMP(), IP(flags="MF")/UDP(), IP(frag=1)/TCP(),
    IP(proto=6)/Raw(b"x"), IP()/UDP(len=2), IP()/TCP(dataofs=2),
])
def test_skip(frame):
    assert parse(frame) is None
