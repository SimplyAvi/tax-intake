"""Intent: the captain's ask that the client list searches by last name, first name or client number, and that "Last, First" works.
Fixture: names as the vault stores them (first name first, the way a person types a new client)."""
from taipilot import lists


def test_a_search_matches_last_name_first_name_client_number_and_last_comma_first():
    assert lists.matches("garcia", 42, "Sam Garcia")
    assert lists.matches("sam", 42, "Sam Garcia")
    assert lists.matches("Garcia, Sam", 42, "Sam Garcia")
    assert lists.matches("42", 42, "Sam Garcia") and lists.matches("C-0042", 42, "Sam Garcia") and lists.matches("0042", 42, "Sam Garcia")


def test_a_search_refuses_other_clients_and_a_swapped_last_and_first_name():
    assert not lists.matches("Garcia, Pat", 42, "Sam Garcia")
    assert not lists.matches("Sam, Garcia", 42, "Sam Garcia")
    assert not lists.matches("43", 42, "Sam Garcia")


def test_a_client_number_is_the_client_id_padded_to_four_digits():
    assert lists.number(7) == "C-0007"


def test_a_client_number_filter_accepts_the_bare_id_and_the_shown_number():
    assert [lists.client_id_of(s) for s in ("42", "#42", "0042", "C-0042", "c-0042")] == ["42"] * 5
