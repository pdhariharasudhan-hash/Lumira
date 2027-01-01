import pytest

from app.services.persistence.atomic_json_store import AtomicJsonStore, PersistenceIntegrityError


@pytest.mark.parametrize('raw', [b'{"a":1,"a":2}', b'{"nested":{"x":1,"x":2}}', b'{"a":NaN}', b'{"a":Infinity}', b'{"a":-Infinity}', b'{"a":1e999}', b'\xff', b'{broken'])
def test_invalid_document_is_preserved_on_read_and_update(tmp_path, raw):
    path = tmp_path / 'state.json'
    path.write_bytes(raw)
    store = AtomicJsonStore(path)
    with pytest.raises(PersistenceIntegrityError, match='valid JSON'):
        store.read({})
    with pytest.raises(PersistenceIntegrityError, match='valid JSON'):
        store.update(lambda data: data.clear(), {})
    assert path.read_bytes() == raw


def test_write_rejects_colliding_json_keys_without_replacing_original(tmp_path):
    path = tmp_path / 'state.json'
    store = AtomicJsonStore(path)
    store.write({'original': True})
    original = path.read_bytes()
    with pytest.raises(PersistenceIntegrityError, match='unambiguous'):
        store.write({1: 'numeric', '1': 'text'})
    assert path.read_bytes() == original
    assert list(tmp_path.glob('*.tmp')) == []


def test_valid_unicode_and_finite_numbers_round_trip(tmp_path):
    store = AtomicJsonStore(tmp_path / 'state.json')
    data = {'message': 'வணக்கம்', 'values': [0, -3.25, 1e20, None, True]}
    store.write(data)
    assert AtomicJsonStore(store.path).read() == data


def test_missing_document_uses_independent_default(tmp_path):
    store = AtomicJsonStore(tmp_path / 'missing.json')
    default = {'records': []}
    result = store.read(default)
    result['records'].append(1)
    assert default == {'records': []}
    assert not store.path.exists()


def test_decoder_recursion_error_is_classified_without_overwriting(tmp_path, monkeypatch):
    path = tmp_path / 'state.json'
    path.write_text('{}', encoding='utf-8')
    def fail_decode(*args, **kwargs):
        raise RecursionError('decoder depth exceeded')
    monkeypatch.setattr(AtomicJsonStore, '_decode', staticmethod(fail_decode))
    with pytest.raises(PersistenceIntegrityError, match='valid JSON'):
        AtomicJsonStore(path).read()
    assert path.read_text(encoding='utf-8') == '{}'
