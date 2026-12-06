"""Project operations for immutable reusable weapon/ammunition snapshots."""
import copy
import uuid
from model import EditError, COUNTRIES, preview_document, save_document
from arsenal import snapshot, validate_library


class ResourceLibrary:
    def resources(self, kind, query='', offset=0):
        if kind not in ('weapons', 'ammo'):
            raise EditError('未知资源库。')
        rows = self.original_donors
        if kind == 'ammo':
            grouped = {}
            for donor in self.original_donors:
                aid = donor['ammo_id']
                if aid not in grouped:
                    grouped[aid] = {**donor, 'key': 'retail:' + str(aid), 'owners': []}
                owner = dict(unit=donor['source_id'], name=donor['source_unit'], country=donor['country'], category=donor['category'])
                if owner not in grouped[aid]['owners']:
                    grouped[aid]['owners'].append(owner)
            rows = list(grouped.values())
        custom = [{**item['summary'], 'key': 'custom:' + key, 'name': item['name'], 'custom': True}
                  for key, item in self.doc['library'][kind].items()]
        words = query.casefold().split()
        def match(row):
            text = ' '.join(str(row.get(k, '')) for k in ('name', 'source_unit', 'source_id', 'country', 'caliber', 'weapon_class', 'weapon_subclass', 'primary_target', 'primary_damage', 'owners'))
            text += ' ' + COUNTRIES.get(row.get('country'), '')
            return all(word in text.casefold() for word in words)
        result = [r for r in custom + rows if match(r)]
        return dict(total=len(result), rows=result[offset:offset+60])

    def save_resource(self, kind, body):
        self.fresh()
        if body.get('revision') != self.version:
            raise EditError('配方已变化，请刷新后重试。')
        if kind not in ('weapons', 'ammo'):
            raise EditError('未知资源库。')
        name = body.get('name', '')
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 120:
            raise EditError('请输入 1–120 字的资源名称。')
        uid = int(body['unit'])
        detail = self.preview(uid, body)
        chosen = next((w for w in detail['weapons'] if w['key'] == body.get('mount')), None)
        if chosen is None:
            raise EditError('选择的武器已不存在。')
        document = copy.deepcopy(self.doc)
        document['units'][str(uid)] = self.catalogue.validate(uid, body['values'], self.graph, self.names)
        document['loadouts'][str(uid)] = self.catalogue.validate_loadout(uid, body['loadout'], self.graph, self.doc['library'])
        g, names, _, _, _ = self.catalogue.project()
        effective, _ = preview_document(self.catalogue, g, names, document)
        summary = {k: v for k, v in chosen.items() if k not in ('edit', 'ammo_values')}
        summary['rounds'] = chosen['display_rounds']
        unit = self.catalogue.units[uid]
        summary.update(source_unit=detail['name'], source_id=uid, country=unit['country'], category=unit['category'], custom=True)
        key = uuid.uuid4().hex[:12]
        # Saving a resource leaves unit drafts untouched until Save Unit.
        saved = copy.deepcopy(self.doc)
        saved['library'][kind][key] = dict(name=name.strip(), bundle=snapshot(effective, chosen['mount_id'] if kind == 'weapons' else chosen['ammo_id']), summary=summary)
        validate_library(saved, self.catalogue)
        save_document(saved, self.path)
        self.reload()
        return dict(key='custom:' + key, revision=self.version, changes=self.changes(), name=name.strip())
