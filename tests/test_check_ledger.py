from blagent.check.ledger import Txn, Ledger


def test_fresh_transaction_commits():
    L = Ledger()
    t = Txn(rev=1, base=0, agent="a", reads=frozenset({"p1"}), writes=frozenset({"p2"}))
    r = L.commit(t)
    assert r["ok"] and r["rev"] == 1


def test_stale_transaction_is_refused_with_its_conflict():
    L = Ledger()
    L.commit(Txn(rev=1, base=0, agent="a", writes=frozenset({"p2"})))
    # agent b started from rev 0 and wants to write p2, which a already changed
    b = Txn(rev=1, base=0, agent="b", reads=frozenset(), writes=frozenset({"p2"}))
    r = L.commit(b)
    assert not r["ok"] and r["conflict"] == ["p2"]


def test_commutation_rule():
    a = Txn(rev=1, base=0, agent="a", reads=frozenset({"x"}), writes=frozenset({"y"}))
    b = Txn(rev=1, base=0, agent="b", reads=frozenset({"z"}), writes=frozenset({"w"}))
    # disjoint read-plus-write sets -> either order, same result
    assert a.covers(b) and b.covers(a)
    c = Txn(rev=1, base=0, agent="c", reads=frozenset({"y"}), writes=frozenset({"z"}))
    # a writes y, c reads y -> not commutable
    assert not a.covers(c)


def test_undo_records_itself_and_refuses_when_a_later_txn_read_the_path():
    L = Ledger()
    L.commit(Txn(rev=1, base=0, agent="a", writes=frozenset({"p"})))
    L.commit(Txn(rev=2, base=1, agent="b", reads=frozenset({"p"}), writes=frozenset({"q"})))
    r = L.undo(1)
    # b (rev 2) read p, which rev 1 wrote -> undo is blocked, not silent
    assert not r["ok"] and "p" in r["blocked"]
