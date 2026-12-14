from flowray.capture import Packet
from flowray.features import FlowTable


def packet(time_us, reverse=False, protocol="TCP"):
    a, b = ("192.0.2.1", 123), ("192.0.2.2", 80)
    return Packet(time_us, protocol, b, a) if reverse else Packet(time_us, protocol, a, b)


def test_direction_protocol_and_flush():
    table = FlowTable()
    # Start with the endpoints reversed to show that arrival order defines forward.
    table.add(packet(0, True))
    table.add(packet(1))
    table.add(packet(2, protocol="UDP"))
    tcp, udp = table.flush()
    assert tcp.first.source == packet(0, True).source
    assert (tcp.forward, tcp.backward, udp.forward) == (1, 1, 1)
    assert table.flush() == []


def test_idle_deadline():
    table = FlowTable()
    table.add(packet(0))
    assert table.expire(29_999_999) == []
    assert table.add(packet(30_000_000)).forward == 1
    assert len(table.expire(60_000_000)) == 1
    assert not table.flush()


def test_active_deadline():
    table = FlowTable()
    # Keep gaps below the idle limit to isolate the maximum flow lifetime.
    for second in range(0, 120, 20):
        assert table.add(packet(second * 1_000_000)) is None
    assert table.add(packet(120_000_000)).forward == 6
    assert table.flush()[0].first.time_us == 120_000_000


def test_feature_order_and_microseconds():
    from flowray.features import FEATURES, vector

    assert FEATURES == ("Flow Duration", "Total Fwd Packets", "Total Backward Packets")
    table = FlowTable()
    table.add(packet(100))
    assert vector(table.flush()[0]) == (0, 1, 0)
    table.add(packet(100))
    table.add(packet(200, True))
    # From 100 to 5100 microseconds we saw two forward packets and one reply.
    table.add(packet(5100))
    assert vector(table.flush()[0]) == (5000, 2, 1)


def test_invalid_vectors():
    import numpy as np
    from flowray.features import valid_rows

    rows = np.array([[0, 1, 0], [0, 0, 1], [-1, 1, 0], [1, 2, .5],
                     [np.nan, 1, 0], [np.inf, 1, 0]])
    assert valid_rows(rows).tolist() == [True, False, False, False, False, False]
