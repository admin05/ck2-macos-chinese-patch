"""Build the reviewed gameplay UI source using the verified wide token encoder."""
from __future__ import annotations
from collections import Counter
import csv
import io
from pathlib import Path
import re

from build_popup_localisation import is_popup_key, missing_popup_translations
from validate_localisation import PLACEHOLDER_RE, expected_placeholders, validate

ROOT = Path(__file__).resolve().parents[1]
SOURCES = (ROOT / 'localisation/core-ui.tsv', ROOT / 'localisation/wide-ui.tsv',
           ROOT / 'localisation/gameplay-ui.tsv', ROOT / 'localisation/realm-ui.tsv',
           ROOT / 'localisation/missing-ui.tsv', ROOT / 'localisation/grammar-ui.tsv',
           ROOT / 'localisation/font-gap-ui.tsv', ROOT / 'localisation/content-review.tsv',
           ROOT / 'localisation/quality-review.tsv', ROOT / 'localisation/context-ui.tsv',
           ROOT / 'localisation/diplomacy-review.tsv', ROOT / 'localisation/alert-ui.tsv')
LITERAL_CONTROLS = {0xa0, 0xa1, 0xa3, 0xa4, 0xa7}
MAX_ENCODED_BYTES = 1536  # Leave room for resolved names in the 2048-byte renderer.
FONT_RESOURCES = {'Arial12_bold': 'zh-hans-14', 'arial15bold': 'zh-hans-14',
                  'headline': 'zh-hans-24', 'vic_36': 'zh-hans-24',
                  'decorative': 'zh-hans-24', 'decorative_color': 'zh-hans-24'}

GAMEPLAY_CSV = 'localisation/gameplay_ui.csv'
POPUP_CSV = 'localisation/00_ck2_popups.csv'


def package_localisation(data: bytes) -> dict[str, bytes]:
    """Load popup text before the vanilla and community CSV files."""
    rows = csv.reader(io.StringIO(data.decode('latin-1'), newline=''), delimiter=';')
    header = next(rows)
    streams = {name: io.StringIO(newline='') for name in (GAMEPLAY_CSV, POPUP_CSV)}
    writers = {name: csv.writer(stream, delimiter=';', lineterminator='\n')
               for name, stream in streams.items()}
    for writer in writers.values():
        writer.writerow(header)
    # CK2 keeps the first occurrence of a key. Put these entries ahead of
    # both the capitalized DLC files and the shared gameplay translations.
    for row in rows:
        member = POPUP_CSV if is_popup_key(row[0]) else GAMEPLAY_CSV
        writers[member].writerow(row)
    return {name: stream.getvalue().encode('latin-1') for name, stream in streams.items()}

# A few vanilla interface files refer to labels that are not present in the
# game's localisation tables. Keep these additions in the generated overlay so
# the source TSVs remain tied to verifiable vanilla entries.
GENERATED_UI_ENTRIES = {
    'BROWSER_BACK': '后退',
    'BROWSER_FORWARD': '前进',
    'BROWSER_RELOAD': '重新加载',
    'CAMPAIGN_FUND_CARDINALS_TOOLTIP': '资助枢机主教',
    'IRONMAN_MODE': '铁人模式',
    'MAPMODE_TRADE_REPUBLICS': '贸易共和国',
    'MAPMODE_TRADE_REPUBLICS_DESC': '显示商业共和国的贸易区。',
    'RELOAD_SCRIPT': '重新加载脚本',
    'PRINT_RANDOM_LOG': '输出随机日志',
    'REFORMATION_FEATURE_CLOSE': '关闭',
    'REQUIRED_DLC': '需要的 DLC',
    'CHAT_TEXT_PLACEHOLDER': '聊天内容显示于此',
    # A few additional GUI labels are embedded directly in interface files
    # and have no corresponding vanilla localisation key.
    'CRUSADE_BENEFICIARY_NAME': '十字军受益人',
    'OFFMAP_RULER_NAME': '统治者',
    'SLIDER_EXAMPLE': '滑块示例',
    'DOUBLESLIDER_EXAMPLE': '双滑块示例',
    'CHECKBOX_EXAMPLE': '复选框示例',
    'OPTION_EXAMPLE': '选项示例',
    # Domestic view labels that are referenced by vanilla GUI files but do
    # not have standalone entries in the shipped localisation tables.
    'LAWS': '法律',
    'NOMINATE_SUCCESSOR': '提名继承人',
    'LABEL_HEIR': '继承人',
    'LABEL_PRETENDERS': '觊觎者',
    'NUMBER': '数量',
    'TECH_GROUP_MILITARY': '军事',
    'TECH_GROUP_ECONOMY': '经济',
    'TECH_GROUP_CULTURE': '文化',
    'FROM_DEMESNE': '直属领地',
    'FROM_VASSALS': '封臣',
    'HIRED': '雇佣',
    'MIL_VASSALS': '封臣',
    'MIL_MERCANARIES': '雇佣兵',
    'MIL_HOLY_ORDERS': '骑士团',
    'MIL_RANK': '等级',
    'MIL_NAME': '名称',
    'MIL_COST': '费用',
    'MIL_TOTAL_STRENGTH': '总兵力',
    'MIL_MONTHLY_COST': '每月费用',
    'BUTTON_HIRE': '雇佣',
    'PLOT_TARGET': '目标',
    'PLOT_BACKERS': '支持者',
    'PLOT_PLOT_POWER': '阴谋力量',
    'PLOT_BACKED_PLOTS': '支持的阴谋',
    'PLOT_DECISIONS': '决议',
    'PRISONERS_LABEL': '囚犯',
    'PLOTTERS_LABEL': '阴谋者',
    'THREATS_LABEL': '威胁',
    'PLOTS_NAME': '姓名',
    'PLOTS_TITLE': '头衔',
    'PLOTS_OPINION': '好感',
    'PLOTS_TIMEINPRISON': '入狱时间',
    'PLOTS_ACTIONS': '操作',
    'PLOTS_PLOT': '阴谋',
    'PLOTS_TARGET': '目标',
    'PLOTS_BACKERS': '支持者',
    # Scripted outputs absent from the vanilla tables, plus canonical actor
    # labels and their mixed-case script aliases. Cover both spellings without
    # relying on the engine's key case handling.
    'ACTOR': '男演员',
    'ACTRESS': '女演员',
    'Actor': '男演员',
    'Actress': '女演员',
    'String_friendly_to_outsiders': '对外友好',
    'String_July': '七月',
    'String_Airag': '马奶酒',
    # A shared English adjective can need different Chinese words for a ruler
    # and a building. Wonder scripts use these context-specific outputs.
    'CK2MC_WONDER_OLD': '古老的',
    'CK2MC_WONDER_MAGNIFICENT': '壮丽的',
    # Vanilla event options with no entry in any shipped localisation table.
    # LT.21100 is hidden; 50022/30046/LT.20433 can display these labels.
    'EVTOPTA_LT_21100': '王位继承悬而未决。',
    'EVTOPTA50022': '愿逝者安息。',
    'EVTOPTA30046': '这只是个意外，我深感遗憾。',
    'EVTOPTA_LT_20432': '能与你相聚真好。',
    'EVTTOOLTIPHF20329': '幼年统治者将得到治国之道的指导。',
    # These three notification calls are inside vanilla hidden_tooltip blocks;
    # supply labels for completeness without changing their visibility.
    'EVTTOOLTIP89022': '统治者将得知针对继承人的下毒阴谋。',
    'EVTTOOLTIP89024': '统治者将得知继承人离奇身亡的消息。',
    'EVTTOOLTIP89025': '统治者将得知继承人遭妻子毒杀的消息。',
    # Decision IDs acquire implicit title and _desc lookups, including AI and
    # hidden decisions. Supply missing text without changing their scripts.
    'ai_claim_county_if_baron': '取得伯爵领地',
    'ai_claim_county_if_baron_desc': '取得一块伯爵领地，作为统治的基础。',
    'recruit_troops_norse': '招募诺斯战士',
    'recruit_troops_norse_desc': '为劫掠冒险者的部队招募援军。',
    'recruit_troops_nomad': '招募游牧战士',
    'recruit_troops_nomad_desc': '为游牧劫掠冒险者的部队招募援军。',
    'increase_mercenary_size': '扩大佣兵团',
    'increase_mercenary_size_desc': '招募更多士兵，扩大麾下佣兵团的规模。',
    'carousing_with_the_men': '与部下宴饮',
    'carousing_with_the_men_desc': '花些钱与部下聚会消遣，增进同袍情谊。',
    'raiding_adventurer_buy_title': '购买领地',
    'raiding_adventurer_buy_title_desc': '向领地主人提出购买伯爵领地的请求。',
    'china_sends_reinforcements': '中华帝国派遣援军',
    'china_sends_reinforcements_desc': '在战争陷入不利局面时，从中原调集援军。',
    'destroy_artifact': '销毁宝物',
    'rename_wonder': '重命名奇观',
    'build_hospital': '修建医院',
    'build_hospital_desc': '在选定的省份修建医院。',
    'convert_tribal_to_temple': '将部落改建为神殿',
    'convert_tribal_to_temple_desc': '将选定的部落地产改建为神殿。',
    # Both tribal levels explicitly reference this absent description. The
    # existing castle equivalent is present in v3_01.csv; keep its meaning.
    'tb_culture_arberian_1_desc': '这些马厩使统治者能够维持一支由阿尔巴尼亚精锐轻骑兵组成的部队。',
    # Retained scripted-effect helpers lack vanilla text entries. They advance
    # progress counters; do not claim that the final title has been attained.
    'tooltip_becoming_grand_mistress': '朝成为女大宗师更进一步。',
    'tooltip_becoming_iron_matron': '朝成为铁腕主母更进一步。',
    'tooltip_becoming_virago': '朝成为女中豪杰更进一步。',
    'tooltip_becoming_atoner': '朝成为赎罪者更进一步。',
    'tooltip_becoming_manservant': '朝成为男仆更进一步。',
    'tooltip_becoming_stud': '朝成为种马更进一步。',
    'tooltip_becoming_grand_paramour': '朝成为情场宗师更进一步。',
    'tooltip_becoming_judicator': '朝成为裁决者更进一步。',
    'tooltip_becoming_subjugator': '朝成为征服者更进一步。',
    'tooltip_becoming_prim': '朝成为端庄者更进一步。',
    'tooltip_becoming_doll': '朝成为玩偶更进一步。',
    'tooltip_becoming_breeder': '朝成为生育者更进一步。',
    # Vanilla uses both CHURH and CHURCH spellings. Preserve the existing
    # translated reason and dynamic recipient for the correctly spelled key.
    'POPE_AIREASON_MODIFIER_LOAN_CHURCH_IS_BANKRUPT': '教会没有资金援助[Root.GetTitledFirstName]',
}


def encode_text(text: str, encode_token, available: set[int]) -> bytes:
    output = bytearray()
    for char in text:
        glyph = ord(char)
        if glyph < 32 or char == '~':
            raise ValueError(f'unsupported literal control U+{glyph:04X}')
        if glyph < 128 or glyph in LITERAL_CONTROLS:
            output.append(glyph)
        elif glyph in available:
            output.extend(encode_token(glyph))
        else:
            raise ValueError(f'font glyph missing: U+{glyph:04X} {char}')
    if len(output) > MAX_ENCODED_BYTES:
        raise ValueError(f'translation exceeds {MAX_ENCODED_BYTES}-byte pre-expansion limit')
    return bytes(output)


def build(game_dir: Path, encode_token, font_ids: dict[str, set[int]],
          sources: tuple[Path, ...] = SOURCES) -> tuple[bytes, dict, list[tuple[str, bytes]]]:
    required_fonts = [f'zh-hans-{size}' for size in (14, 16, 18, 24)]
    if not set(required_fonts).issubset(font_ids):
        raise ValueError('all four UI fonts are required')
    available = set.intersection(*(font_ids[name] for name in required_fonts))
    entries, seen, source_counts = [], set(), {}
    for source in sources:
        errors = validate(source, game_dir)
        if errors:
            raise ValueError(f'{source.name}: ' + '; '.join(errors))
        with source.open(encoding='utf-8-sig', newline='') as handle:
            rows = list(csv.DictReader(handle, delimiter='\t'))
        source_counts[source.name] = len(rows)
        for entry in rows:
            key = entry['key']
            if key in seen:
                raise ValueError(f'duplicate gameplay key: {key}')
            seen.add(key)
            if Counter(expected_placeholders(key, entry['english'])) != Counter(PLACEHOLDER_RE.findall(entry['zh_hans'])):
                raise ValueError(f'placeholder mismatch: {key}')
            try:
                entry['encoded'] = encode_text(entry['zh_hans'], encode_token, available)
            except ValueError as error:
                raise ValueError(f'{key}: {error}') from error
            entries.append(entry)

    recovered = missing_popup_translations(game_dir, seen | GENERATED_UI_ENTRIES.keys())
    source_counts['popup-community'] = len(recovered)
    source_counts['generated-ui'] = len(GENERATED_UI_ENTRIES)
    for key, translation in (GENERATED_UI_ENTRIES | recovered).items():
        if key in seen:
            raise ValueError(f'duplicate gameplay key: {key}')
        try:
            encoded = encode_text(translation, encode_token, available)
        except ValueError as error:
            raise ValueError(f'{key}: {error}') from error
        entries.append({'key': key, 'zh_hans': translation, 'encoded': encoded})
        seen.add(key)

    with (game_dir / 'localisation/text1.csv').open(encoding='cp1252', newline='') as handle:
        header = next(csv.reader(handle, delimiter=';'))
    if not header or header[0] != '#CODE' or header[-1] != 'x':
        raise ValueError('unexpected game localisation header')
    stream = io.StringIO(newline='')
    writer = csv.writer(stream, delimiter=';', lineterminator='\n')
    writer.writerow(header)
    samples, glyphs = [], set()
    dynamic, multiline, long = [], [], []
    for entry in entries:
        value = entry['encoded']
        writer.writerow([entry['key'], value.decode('latin-1'), *([''] * (len(header) - 3)), 'x'])
        text = entry['zh_hans']
        glyphs.update(ord(c) for c in text if ord(c) >= 128 and ord(c) not in LITERAL_CONTROLS)
        if PLACEHOLDER_RE.search(text):
            dynamic.append(entry['key'])
        if '\\n' in text:
            multiline.append(entry['key'])
        visible = re.sub(r'§.', '', PLACEHOLDER_RE.sub('TEST', text))
        if len(visible) >= 40:
            long.append(entry['key'])
        # Resolved fixtures exercise layout without requiring a live court or
        # diplomatic target. Real variable evaluation still needs game tests.
        resolved = PLACEHOLDER_RE.sub('TEST', text)
        resolved_bytes = encode_text(resolved, encode_token, available)
        resolved_bytes = resolved_bytes.replace(b'\\\\n', b'\n').replace(b'\\n', b'\n')
        samples.append((entry['key'], resolved_bytes))
    report = {'entries': len(entries), 'sources': source_counts,
              'unique_glyphs': len(glyphs), 'unique_cjk': sum(0x4e00 <= g <= 0x9fff for g in glyphs),
              'dynamic_entries': dynamic, 'multiline_entries': multiline, 'long_entries': long,
              'max_encoded_bytes': max(len(e['encoded']) for e in entries),
              'validated_fonts': required_fonts,
              'font_resource_aliases': FONT_RESOURCES,
              'status': 'source and encoding validated; in-game UI verification required'}
    return stream.getvalue().encode('latin-1'), report, samples
