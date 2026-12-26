"""Direct-mode tests for AuthorityRule. No network, no Studio: the GenVM runs in memory.

ASCII only.
"""

import pytest

PROMPT = r"(?s).*You are reading one signature block.*"


# s1 preamble / s2 name / s3 capacity / s4 closing
SIGNED = (
    "This settlement instruction is issued by Acme Trading Ltd. "
    "Signed by Jo Leeman. "
    "The signatory signs as managing director. "
    "The parties accept the terms above."
)

REVERSED = (
    "This settlement instruction is issued by Acme Trading Ltd. "
    "Signed by Leeman, Jo. "
    "The signatory signs as managing director. "
    "The parties accept the terms above."
)

WITNESS = (
    "This settlement instruction is issued by Acme Trading Ltd. "
    "Signed by Jo Leeman. "
    "The signatory signs as a witness only. "
    "The parties accept the terms above."
)

OTHER_PERSON = (
    "This settlement instruction is issued by Acme Trading Ltd. "
    "Signed by Maria Silva. "
    "The signatory signs as managing director. "
    "The parties accept the terms above."
)

NO_CAPACITY_SENTENCE = (
    "This settlement instruction is issued by Acme Trading Ltd. "
    "Signed by Jo Leeman. "
    "The parties accept the terms above."
)

SAME_SENTENCE = (
    "This settlement instruction is issued by Acme Trading Ltd. "
    "Signed by Jo Leeman as managing director with full authority. "
    "The parties accept the terms above."
)

LIST = "Jo Leeman, Ana Silva"


def _helpers():
    """Load the pure helpers without the GenVM, so the comparison is tested directly."""
    import pathlib

    source = pathlib.Path("contracts/authority_rule.py").read_text()
    head = source.split("# ------------------------------------------------------------------- contract")[0]
    head = head.split("from genlayer import *")[1]
    namespace = {}
    exec(compile(head, "authority_rule_helpers", "exec"), namespace)
    return namespace


def _run(direct_deploy, label="settlement"):
    return direct_deploy("contracts/authority_rule.py", label)


def _say(name, capacity):
    return '{"name": ' + str(name) + ', "capacity": ' + str(capacity) + "}"


# ------------------------------------------------------------------ helpers only
def test_folding_makes_one_name_out_of_many_printings():
    fold = _helpers()["_fold"]

    assert fold("Jo Leeman") == "jo leeman"
    assert fold("LEEMAN, JO") == "leeman jo"
    assert fold("  Jo   Leeman. ") == "jo leeman"
    assert fold("Jo-Leeman") == "jo leeman"
    assert fold("Jo O'Leeman") == "jo o leeman"


def test_a_name_is_a_run_of_whole_words_not_a_substring():
    helpers = _helpers()
    has_run = helpers["_has_run"]

    sentence = "signed by jo leeman".split(" ")
    assert has_run(sentence, ["jo", "leeman"]) is True
    assert has_run(sentence, ["jo", "lee"]) is False
    assert has_run(sentence, ["leeman", "jo"]) is False
    assert has_run(sentence, ["by", "jo", "leeman"]) is True


def test_words_apart_are_never_joined_into_a_name():
    helpers = _helpers()
    has_run = helpers["_has_run"]

    joined = "jo silva and lee brown signed".split(" ")
    assert has_run(joined, ["jo", "lee"]) is False
    assert has_run(joined, ["jo", "silva"]) is True


def test_a_signature_block_is_read_in_either_word_order():
    helpers = _helpers()
    names_the_signer = helpers["_names_the_signer"]

    printed = "signed by jo leeman".split(" ")
    surname_first = "signed by leeman jo".split(" ")
    assert names_the_signer(printed, ["jo", "leeman"]) is True
    assert names_the_signer(surname_first, ["jo", "leeman"]) is True
    assert names_the_signer(printed, ["jo", "lee"]) is False


def test_the_reverse_test_is_only_for_names_of_more_than_one_word():
    helpers = _helpers()
    names_the_signer = helpers["_names_the_signer"]

    sentence = "signed by j".split(" ")
    assert names_the_signer(sentence, ["j"]) is True


def test_a_usable_name_is_two_to_five_whole_words():
    helpers = _helpers()
    entry_ok = helpers["_entry_ok"]

    assert entry_ok(["jo", "leeman"]) is True
    assert entry_ok(["jo"]) is False
    assert entry_ok(["a", "b", "c", "d", "e", "f"]) is False
    assert entry_ok(["jo", "leeman", "silva", "santos", "junior"]) is True
    assert entry_ok([]) is False


def test_a_policy_list_is_split_and_canonicalised():
    split_entries = _helpers()["_split_entries"]

    entries, bad = split_entries("Jo Leeman, LEEMAN; Ana Silva")
    assert bad is False
    assert [word for entry in entries for word in entry] == [
        "jo",
        "leeman",
        "leeman",
        "ana",
        "silva",
    ]


def test_a_policy_list_that_cannot_be_a_list_of_people_is_refused():
    split_entries = _helpers()["_split_entries"]

    for bad_list in ("", ",", "Jo Leeman,", "Jos\u00e9 Silva", "x, Jo Leeman", "Jo, Ana, Kim, Raj, "
                     "Lea, Max, Ned, Ola, Pia"):
        entries, bad = split_entries(bad_list)
        assert bad is True
        assert entries == []


def test_a_capacity_is_one_to_four_whole_words():
    helpers = _helpers()
    capacity_ok = helpers["_capacity_ok"]
    words = helpers["_words"]
    fold = helpers["_fold"]

    assert capacity_ok(words(fold("treasurer"))) is True
    assert capacity_ok(words(fold("managing director"))) is True
    assert capacity_ok(words(fold("authorised representative of the buyer entity"))) is False
    assert capacity_ok(words(fold(""))) is False


def test_a_sentence_carrying_letters_outside_ascii_is_flagged():
    has_foreign_letters = _helpers()["_has_foreign_letters"]

    assert has_foreign_letters("Signed by Jo Leeman.") is False
    assert has_foreign_letters("Signed by Jos\u00e9 Silva.") is True


def test_the_sentences_are_numbered_the_same_way_as_the_document_is_read():
    units = _helpers()["_units"]

    assert len(units(SIGNED)) == 4
    assert units(SIGNED)[1] == "signed by jo leeman"
    assert units(SIGNED)[2] == "the signatory signs as managing director"


# ---------------------------------------------------------------- the verdicts
def test_a_listed_signer_in_the_required_capacity_is_authorized(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 3))

    assert gate.check("a1", SIGNED, LIST, "managing director") == "AUTHORIZED"
    assert gate.is_authorized("a1") is True
    assert gate.verdict_of("a1") == "AUTHORIZED"
    assert gate.signer_of("a1") == "jo leeman"
    assert gate.capacity_of("a1") == "managing director"
    assert gate.allowed_of("a1") == "jo leeman|ana silva"
    assert gate.matched_of("a1") == "1"
    assert gate.name_text_of("a1") == "signed by jo leeman"
    assert gate.capacity_text_of("a1") == "the signatory signs as managing director"
    assert gate.slots_of("a1") == "n=2|c=3"
    assert gate.counts_of("a1") == "2,1,1"
    assert gate.unit_count_of("a1") == 4


def test_the_second_entry_of_the_list_is_found_and_named(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 3))
    text = SIGNED.replace("Jo Leeman", "Ana Silva")

    assert gate.check("a2", text, LIST, "managing director") == "AUTHORIZED"
    assert gate.signer_of("a2") == "ana silva"
    assert gate.matched_of("a2") == "2"


def test_a_surname_first_signature_block_is_still_the_same_person(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 3))

    assert gate.check("a3", REVERSED, LIST, "managing director") == "AUTHORIZED"
    assert gate.is_authorized("a3") is True
    assert gate.signer_of("a3") == "jo leeman"
    assert gate.name_text_of("a3") == "signed by leeman jo"


def test_a_partial_name_is_not_the_listed_person(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 3))

    # The list holds Jo Leeman; the document is signed by Jo Lee. A substring test would
    # authorise this. A whole word run does not.
    assert gate.check("a4", SIGNED.replace("Jo Leeman.", "Jo Lee."), LIST,
                      "managing director") == "NOT_LISTED"
    assert gate.is_authorized("a4") is False
    assert gate.signer_of("a4") == ""
    assert gate.matched_of("a4") == "0"
    assert gate.counts_of("a4") == "2,0,0"


def test_a_longer_name_is_not_the_listed_person(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 3))

    assert gate.check("a5", SIGNED.replace("Jo Leeman.", "Jo Leeman Silva."), LIST,
                      "managing director") == "AUTHORIZED"
    assert gate.signer_of("a5") == "jo leeman"


def test_two_separate_names_in_one_sentence_are_not_joined(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 3))
    text = (
        "This settlement instruction is issued by Acme Trading Ltd. "
        "Signed by Jo Silva and Lee Brown. "
        "The signatory signs as managing director. "
        "The parties accept the terms above."
    )

    assert gate.check("a6", text, "Jo Lee, Ana Silva", "managing director") == "NOT_LISTED"


def test_a_person_who_is_not_on_the_list_is_not_authorized(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 3))

    assert gate.check("a7", OTHER_PERSON, LIST, "managing director") == "NOT_LISTED"
    assert gate.is_authorized("a7") is False


def test_the_right_person_in_the_wrong_capacity_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 3))

    assert gate.check("a8", WITNESS, LIST, "managing director") == "WRONG_CAPACITY"
    assert gate.is_authorized("a8") is False
    assert gate.signer_of("a8") == "jo leeman"
    assert gate.counts_of("a8") == "2,1,0"
    assert gate.capacity_text_of("a8") == "the signatory signs as a witness only"


def test_a_witness_is_authorized_when_the_policy_only_requires_a_witness(direct_vm,
                                                                       direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 3))

    assert gate.check("a9", WITNESS, LIST, "witness") == "AUTHORIZED"
    assert gate.is_authorized("a9") is True


def test_a_capacity_that_is_never_stated_is_not_a_capacity(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 0))

    assert gate.check("b1", NO_CAPACITY_SENTENCE, LIST, "managing director") == "NO_CAPACITY"
    assert gate.is_authorized("b1") is False
    assert gate.signer_of("b1") == "jo leeman"
    assert gate.slots_of("b1") == "n=2|c=0"
    assert gate.counts_of("b1") == "2,1,0"


def test_a_name_and_a_capacity_in_one_sentence_are_read_as_both_slots(direct_vm,
                                                                     direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 2))

    assert gate.check("b2", SAME_SENTENCE, LIST, "managing director") == "AUTHORIZED"
    assert gate.slots_of("b2") == "n=2|c=2"
    assert gate.name_text_of("b2") == gate.capacity_text_of("b2")


def test_two_authorised_names_that_both_fit_are_ambiguous(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 3))

    assert gate.check("b3", SIGNED, "Jo Leeman, Leeman Jo", "managing director") == "AMBIGUOUS"
    assert gate.is_authorized("b3") is False
    assert gate.signer_of("b3") == ""
    assert gate.counts_of("b3") == "2,2,0"


def test_an_ambiguous_reading_of_three_entries_counts_every_match(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 3))
    text = SIGNED.replace("Jo Leeman.", "Jo Leeman Silva.")

    assert gate.check("b4", text, "Jo Leeman, Jo Leeman Silva, Ana Silva",
                      "managing director") == "AMBIGUOUS"
    assert gate.is_authorized("b4") is False
    assert gate.counts_of("b4") == "3,2,0"


def test_no_name_sentence_is_no_name(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(0, 3))

    assert gate.check("b5", SIGNED, LIST, "managing director") == "NO_NAME"
    assert gate.is_authorized("b5") is False
    assert gate.slots_of("b5") == "n=0|c=3"


def test_a_name_sentence_with_letters_outside_ascii_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 3))

    assert gate.check("b6", SIGNED.replace("Jo Leeman", "Jos\u00e9 Leeman"), LIST,
                      "managing director") == "UNUSABLE"


def test_a_capacity_sentence_with_letters_outside_ascii_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 3))

    assert gate.check("b7", SIGNED.replace("managing director", "gestor \u00e7\u00e3o"), LIST,
                      "managing director") == "UNUSABLE"


def test_prose_instead_of_findings_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, "The document is signed by the managing director.")

    assert gate.check("b8", SIGNED, LIST, "managing director") == "UNUSABLE"
    assert gate.counts_of("b8") == "2,0,0"


def test_a_slot_given_as_text_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"name": "2", "capacity": 3}')

    assert gate.check("b9", SIGNED, LIST, "managing director") == "UNUSABLE"


def test_a_sentence_outside_the_document_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 9))

    assert gate.check("c1", SIGNED, LIST, "managing director") == "UNUSABLE"


def test_a_missing_slot_is_read_as_no_sentence(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"name": 2}')

    assert gate.check("c2", SIGNED, LIST, "managing director") == "NO_CAPACITY"


def test_a_negative_slot_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"name": 2, "capacity": -3}')

    assert gate.check("c3", SIGNED, LIST, "managing director") == "UNUSABLE"


# --------------------------------------------------------------- no arithmetic
def test_figures_in_the_document_cannot_change_a_verdict(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 3))
    text = (
        "This instruction releases a revenue of -600 against a cost of -800. "
        "Signed by Jo Leeman. "
        "The signatory signs as managing director. "
        "The balance is -25 percent and the divisor is 0."
    )

    assert gate.check("c4", text, LIST, "managing director") == "AUTHORIZED"
    assert gate.is_authorized("c4") is True


# --------------------------------------------------------------------- refusals
def test_an_unknown_case_fails_closed(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    assert gate.is_authorized("never-seen") is False
    assert gate.verdict_of("never-seen") == ""
    assert gate.signer_of("never-seen") == ""
    assert gate.allowed_of("never-seen") == ""
    assert gate.matched_of("never-seen") == ""
    assert gate.counts_of("never-seen") == ""
    assert gate.unit_count_of("never-seen") == 0
    assert gate.unit_text("never-seen", 1) == ""


def test_a_duplicated_entry_in_the_policy_list_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("DUP_ALLOWED"):
        gate.check("d1", SIGNED, "Jo Leeman, jo  LEEMAN", "managing director")


def test_a_policy_list_that_is_not_a_list_of_names_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    for bad_list in ("", "Jo Leeman,", "Jos\u00e9 Silva"):
        with direct_vm.expect_revert("BAD_ALLOWED"):
            gate.check("d2", SIGNED, bad_list, "managing director")


def test_a_capacity_the_policy_cannot_use_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    for bad_capacity in ("", "  ", "the authorised representative of the buyer entity"):
        with direct_vm.expect_revert("BAD_CAPACITY"):
            gate.check("d3", SIGNED, LIST, bad_capacity)


def test_a_text_outside_the_limits_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_TEXT"):
        gate.check("d4", "too short", LIST, "managing director")
    with direct_vm.expect_revert("BAD_TEXT"):
        gate.check("d5", "Signed by Jo Leeman. " * 300, LIST, "managing director")


def test_a_document_the_contract_cannot_number_in_full_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    many = "Signed by Jo Leeman. " * 61
    with direct_vm.expect_revert("TOO_MANY_UNITS"):
        gate.check("d6", many, LIST, "managing director")


def test_a_case_id_with_spaces_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_CASE_ID"):
        gate.check("two words", SIGNED, LIST, "managing director")


def test_a_case_is_checked_once(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 3))
    gate.check("d7", SIGNED, LIST, "managing director")
    with direct_vm.expect_revert("CASE_EXISTS"):
        gate.check("d7", SIGNED, LIST, "managing director")


def test_a_site_label_outside_the_limits_is_refused(direct_deploy):
    with pytest.raises(Exception):
        direct_deploy("contracts/authority_rule.py", "xy")


def test_the_contract_reports_its_own_state(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 3))
    assert gate.site_name() == "settlement"
    assert gate.case_count() == 0
    assert gate.config() == "settlement|0 cases"

    gate.check("e1", SIGNED, LIST, "managing director")

    assert gate.case_count() == 1
    assert gate.config() == "settlement|1 cases"
    assert gate.text_of("e1") == SIGNED
    assert gate.unit_text("e1", 2) == "signed by jo leeman"
    assert gate.unit_text("e1", 99) == ""


# ------------------------------------------------------------------- validators
def test_validator_agrees_on_the_derived_signal(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 3))
    gate.check("e2", SIGNED, LIST, "managing director")
    assert direct_vm.run_validator() is True


def test_validator_rejects_a_slot_the_leader_changed(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 3))
    gate.check("e3", SIGNED, LIST, "managing director")
    assert direct_vm.run_validator(leader_result={"signal": "OK:n=3|c=2"}) is False


def test_validator_rejects_a_reading_reported_as_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 3))
    gate.check("e4", SIGNED, LIST, "managing director")
    assert direct_vm.run_validator(leader_result={"signal": "UNUSABLE"}) is False


def test_validator_rejects_a_payload_without_a_signal(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 3))
    gate.check("e5", SIGNED, LIST, "managing director")
    assert direct_vm.run_validator(leader_result={"name": 2}) is False


def test_validator_rejects_a_leader_that_errored(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(2, 3))
    gate.check("e6", SIGNED, LIST, "managing director")
    assert direct_vm.run_validator(leader_error=RuntimeError("boom")) is False
