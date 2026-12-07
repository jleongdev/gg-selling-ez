"""A generated description must not open with a Product Name / Category header."""

import pytest

from core.listing_text import strip_listing_header

BODY = "Adorable FamilyMart capybara plush toy, perfect for collectors.\n\n• Brand: FamilyMart"


@pytest.mark.parametrize(
    "header",
    [
        "Product Name: FamilyMart Capybara Plush Toy\n\nCategory: Toys & Games\n\nDescription:\n",
        "**Product Name:** Capybara\n**Category:** Toys\n\n**Description:**\n",
        "## Product Name: Capybara\nCategory: Toys\n## Description\n",
        "Nama Produk: Mainan Lembut Capybara\n\nKategori: Mainan & Permainan\n\nPenerangan:\n",
        "产品名称：全家便利店水豚毛绒玩具\n\n类别：玩具与游戏\n\n描述：\n",
        "Category: Toys\n",
        "Description:\n",
    ],
)
def test_header_is_removed(header):
    assert strip_listing_header(header + BODY) == BODY


def test_description_label_with_text_on_the_same_line_keeps_the_text():
    assert strip_listing_header("Product Name: X\nDescription: Adorable plush.\nMore.") == "Adorable plush.\nMore."


def test_text_without_a_header_is_unchanged():
    assert strip_listing_header(BODY) == BODY


def test_labels_later_in_the_text_stay():
    text = "Adorable plush.\n\nCategory: Toys\n• Brand: FamilyMart"
    assert strip_listing_header(text) == text


def test_prose_starting_with_the_word_description_stays():
    text = "Description of the box: slightly dented."
    assert strip_listing_header(text) == text


@pytest.mark.parametrize("value", [None, ""])
def test_empty_input(value):
    assert strip_listing_header(value) == (value or "")
