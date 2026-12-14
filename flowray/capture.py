"""Read passive IPv4 transport metadata without retaining packets."""

from dataclasses import dataclass

from scapy.all import IP, TCP, UDP, conf, sniff


# A packet is one observation. Several packets can form one flow,
# which is the unit the classifier labels.
@dataclass(frozen=True)
class Packet:
    time_us: int
    protocol: str
    source: tuple[str, int]
    destination: tuple[str, int]


def parse(frame):
    ip = frame.getlayer(IP)
    # Fragments may lack the port numbers needed to group packets reliably.
    if ip is None or ip.version != 4 or ip.frag or ip.flags.MF:
        return None
    transport = ip.payload
    if ip.proto == 6 and isinstance(transport, TCP):
        if transport.dataofs is not None and transport.dataofs < 5:
            return None
        protocol = "TCP"
    elif ip.proto == 17 and isinstance(transport, UDP):
        if transport.len is not None and transport.len < 8:
            return None
        protocol = "UDP"
    else:
        return None
    if ip.ihl is not None and ip.ihl < 5:
        return None
    # Scapy timestamps use seconds. Convert to microseconds so live flow
    # durations use the same units as the training data.
    return Packet(
        int(frame.time * 1_000_000), protocol,
        (ip.src, transport.sport), (ip.dst, transport.dport),
    )


def capture(interface, consume, tick):
    """Keep one socket open while allowing periodic expiry during silence."""
    def receive(frame):
        packet = parse(frame)
        if packet is not None:
            consume(packet)

    listener = conf.L2listen(iface=interface)
    try:
        while not listener.closed:
            # Process each frame as it arrives. The timeout lets tick() close
            # idle flows even when no new packets arrive.
            sniff(opened_socket=listener, store=False, prn=receive, timeout=1,
                  chainCC=True)
            tick()
        raise OSError("Capture socket closed unexpectedly")
    finally:
        listener.close()
