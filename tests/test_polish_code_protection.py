"""Code remains opaque to prose edits, including less common Markdown delimiters."""
import pytest

from graphpaper.polish import _validate_candidate, mask, unmask


@pytest.mark.parametrize('code', [
    '````sh\nprintf before\n```\nsource_operation\n````',
    '~~~~sh\nprintf before\n~~~\nsource_operation\n~~~~',
    '`````sh\nprintf before\n````\nsource_operation\n``````',
    '  ````sh\nprintf before\n  ```\nsource_operation\n   `````',
    '```sh\nsource_operation\n```',
    '~~~sh\nsource_operation\n~~~~',
    '````sh\r\nprintf before\r\n```\r\nsource_operation\r\n`````',
    '~~~sh\n```\nsource_operation\n~~~',
    '```sh\n``` not a closing fence\nsource_operation\n```',
    '    printf before\n\n    source_operation\n    printf after',
    '\tprintf before\n\n\tsource_operation',
    '  \tprintf before\n  \tsource_operation',
    '`` use `source_operation` here ``',
    '``` use ``source_operation`` here ```',
    '`` use `literal` then\nsource_operation here ``',
    '`` use ```literal``` then source_operation ``',
], ids=[
    'backticks-with-shorter-fence', 'tildes-with-shorter-fence',
    'longer-closing-fence', 'indented-fence', 'ordinary-backticks',
    'ordinary-tildes', 'windows-line-endings', 'different-fence-character',
    'closing-fence-with-text', 'space-indented-code', 'tab-indented-code',
    'mixed-indented-code', 'double-backtick-inline', 'triple-backtick-inline',
    'multiline-inline', 'inline-with-longer-literal-run',
])
def test_code_body_cannot_be_changed_by_a_prose_replacement(code):
    original = 'A clear opening.\n\n' + code + '\n\nAn ordinary ending.'
    encoded, saved = mask(original)

    # A writer's wording replacement must never reach the code body. This
    # previously changed the tails of longer fences and indented/inline code.
    proposed = encoded.replace('source_operation', 'different_operation')
    proposed = proposed.replace('A clear opening.', 'A direct opening.')
    candidate = _validate_candidate(proposed, saved, original)

    assert candidate == original.replace('A clear opening.', 'A direct opening.')
    assert 'source_operation' not in encoded
    assert unmask(encoded, saved) == original
    assert 'An ordinary ending.' in encoded


@pytest.mark.parametrize('code', [
    '```sh\nsource_operation',
    '~~~~sh\nprintf before\n~~~\nsource_operation',
    '   `````sh\nsource_operation\n\n# Still part of the code',
    '```source_operation',
], ids=['backtick-to-eof', 'tilde-to-eof', 'long-fence-to-eof', 'opening-at-eof'])
def test_unclosed_fence_protects_everything_through_end_of_input(code):
    original = 'An opening.\n\n' + code
    encoded, saved = mask(original)
    proposed = encoded.replace('source_operation', 'different_operation')

    assert _validate_candidate(proposed, saved, original) == original
    assert code in saved.values()


@pytest.mark.parametrize('code', [
    '````sh\n```\nsource_operation\n````',
    '    source_operation',
    '`` use `source_operation` here ``',
])
def test_editor_cannot_replace_a_code_marker_with_modified_code(code):
    original = 'An opening.\n\n' + code + '\n\nAn ending.'
    encoded, saved = mask(original)
    token = next((token for token, value in saved.items() if value == code), None)
    assert token is not None, 'The complete code span must be protected together.'

    altered = encoded.replace(token, code.replace('source_operation', 'different_operation'))
    with pytest.raises(ValueError, match='protected'):
        _validate_candidate(altered, saved, original)


def test_unmatched_inline_tick_does_not_hide_a_later_paragraph():
    original = 'An unmatched `tick in prose.\n\nA paragraph with `literal_code`.'
    encoded, saved = mask(original)

    assert 'An unmatched `tick in prose.' in encoded
    assert 'A paragraph with ' in encoded
    assert '`literal_code`' in saved.values()
    assert unmask(encoded, saved) == original
