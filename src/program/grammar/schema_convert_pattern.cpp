// src/program/grammar/schema_convert_pattern.cpp - regex pattern to GBNF rule, excluded-string tries, $ref resolution.
#include "schema_convert_internal.hpp"

namespace basalt::program::grammar {

namespace {

constexpr uint32_t kLastChar = 0x10FFFF;

// Characters, as ranges with both ends included.
using CharSet = std::vector<std::pair<uint32_t, uint32_t>>;

// The regex shorthands, as ECMA-262 has them. \s leaves out the vertical tab, see others().
const CharSet kDigits = {{'0', '9'}};
const CharSet kWord = {{'0', '9'}, {'A', 'Z'}, {'_', '_'}, {'a', 'z'}};
const CharSet kSpaces = {{'\t', '\n'}, {'\f', '\r'}, {' ', ' '}, {0xA0, 0xA0}, {0x1680, 0x1680}, {0x2000, 0x200A},
                         {0x2028, 0x2029}, {0x202F, 0x202F}, {0x205F, 0x205F}, {0x3000, 0x3000}, {0xFEFF, 0xFEFF}};

// What a JSON string writes as a backslash and a letter.
constexpr std::pair<uint32_t, char> kShortEscapes[] = {{'"', '"'}, {'\\', '\\'}, {'\b', 'b'}, {'\f', 'f'},
                                                       {'\n', 'n'}, {'\r', 'r'}, {'\t', 't'}};

bool has(const CharSet& s, uint32_t c) {
    return std::any_of(s.begin(), s.end(), [&](const auto& r) { return r.first <= c && c <= r.second; });
}

CharSet complement(CharSet s) {
    std::sort(s.begin(), s.end());
    CharSet out;
    uint32_t next = 0;
    for (const auto& [lo, hi] : s) {
        if (lo > next) out.emplace_back(next, lo - 1);
        next = (std::max)(next, hi + 1);
    }
    if (next <= kLastChar) out.emplace_back(next, kLastChar);
    return out;
}

// Every character but those of `s`, for a negated class or a dot. Control characters that JSON can only write as \u00XX
// are left out: nobody means them, and a model that starts to write \u00e9 would have to end in one.
CharSet others(CharSet s) {
    s.insert(s.end(), {{0x00, 0x07}, {0x0B, 0x0B}, {0x0E, 0x1F}, {0x7F, 0x7F}});
    return complement(std::move(s));
}

std::string class_char(uint32_t cp) {
    switch (cp) {
        case '\\': return "\\\\";
        case '"': return "\\\"";
        case '[': return "\\[";
        case ']': return "\\]";
        case '-': return "\\-";
        case '^': return "\\x5e";
        default: return gbnf_escape_ctl(cpt_to_utf8(cp));
    }
}

std::string class_ranges(const CharSet& s) {
    std::string out;
    for (const auto& [lo, hi] : s) {
        out += class_char(lo);
        if (hi > lo + 1) out += '-';
        if (hi > lo) out += class_char(hi);
    }
    return out;
}

// The rule for one character of `s` as a JSON string writes it: itself, or its escape.
std::string json_char_rule(const CharSet& s) {
    std::vector<std::string> alts;
    CharSet unwritten = complement(s);
    unwritten.insert(unwritten.end(), {{0x00, 0x1F}, {'"', '"'}, {'\\', '\\'}});
    const CharSet raw = complement(unwritten);
    if (!raw.empty())
        alts.push_back(raw.back().second == kLastChar ? "[^" + class_ranges(complement(raw)) + "]" : "[" + class_ranges(raw) + "]");
    std::string letters;
    for (const auto& [c, letter] : kShortEscapes)
        if (has(s, c)) letters += class_char((uint32_t) letter);
    if (!letters.empty()) alts.push_back("[\\\\] [" + letters + "]");
    for (uint32_t c = 0; c < 0x20; ++c)
        if (has(s, c) && std::none_of(std::begin(kShortEscapes), std::end(kShortEscapes), [&](const auto& e) { return e.first == c; }))
            alts.push_back(gbnf_format_literal("\\u00" + std::string(1, "01"[c >> 4]) + "0123456789abcdef"[c & 15]));
    return alts.size() == 1 && letters.empty() ? alts[0] : "(" + join(alts, " | ") + ")";
}

// One character at `i` of a pattern, which moves past it.
uint32_t pattern_char(const std::string& p, size_t& i) {
    const unsigned char c = (unsigned char) p[i];
    const size_t len = c < 0x80 ? 1 : (c >> 5) == 6 ? 2 : (c >> 4) == 14 ? 3 : (c >> 3) == 30 ? 4 : 0;
    if (len == 0 || i + len > p.size()) throw invalid_pattern("invalid UTF-8 in pattern");
    uint32_t cp = len == 1 ? c : c & (0xFFu >> (len + 1));
    for (size_t k = 1; k < len; ++k) {
        const unsigned char d = (unsigned char) p[i + k];
        if ((d & 0xC0) != 0x80) throw invalid_pattern("invalid UTF-8 in pattern");
        cp = (cp << 6) | (d & 0x3F);
    }
    static constexpr uint32_t kMinCp[5] = {0, 0, 0x80, 0x800, 0x10000};
    if (cp < kMinCp[len] || cp > kLastChar || (cp >= 0xD800 && cp <= 0xDFFF)) throw invalid_pattern("invalid UTF-8 in pattern");
    i += len;
    return cp;
}

// What the escape at `i` of a pattern stands for. `i` moves past it.
CharSet pattern_escape(const std::string& p, size_t& i, bool in_class) {
    if (i + 1 >= p.size()) throw invalid_pattern("trailing backslash");
    const char c = p[i + 1];
    i += 2;
    size_t digits = 0;
    switch (c) {
        case 'd': return kDigits;
        case 'D': return others(kDigits);
        case 'w': return kWord;
        case 'W': return others(kWord);
        case 's': return kSpaces;
        case 'S': return others(kSpaces);
        case 't': return {{'\t', '\t'}};
        case 'n': return {{'\n', '\n'}};
        case 'r': return {{'\r', '\r'}};
        case 'f': return {{'\f', '\f'}};
        case 'v': return {{'\v', '\v'}};
        case 'x': digits = 2; break;
        case 'u': digits = 4; break;
        case 'U': digits = 8; break;
        default: break;
    }
    if (digits > 0) {
        uint32_t cp = 0;
        for (; digits > 0; --digits, ++i) {
            const size_t v = i < p.size() ? std::string_view("0123456789abcdefABCDEF").find(p[i]) : std::string_view::npos;
            if (v == std::string_view::npos || cp > kLastChar) throw unsupported_pattern("unsupported escape: \\" + std::string(1, c));
            cp = cp * 16 + (uint32_t) (v < 16 ? v : v - 6);
        }
        if (cp > kLastChar || (cp >= 0xD800 && cp <= 0xDFFF)) throw unsupported_pattern("half a surrogate pair");
        return {{cp, cp}};
    }
    if (in_class && c == 'b') return {{'\b', '\b'}};
    // a letter or a digit means something else (\b, \1, \p{L}); any other character stands for itself
    if ((unsigned char) c >= 0x80 || has(kWord, (uint32_t) c)) throw unsupported_pattern("unsupported escape: \\" + std::string(1, c));
    return {{(uint32_t) c, (uint32_t) c}};
}

// The class at `i` of a pattern, on its '['. `i` moves past its ']'.
CharSet pattern_class(const std::string& p, size_t& i) {
    const auto atom = [&](size_t& at) -> CharSet {
        if (p[at] == '\\') return pattern_escape(p, at, /* in_class */ true);
        const uint32_t cp = pattern_char(p, at);
        return {{cp, cp}};
    };
    const auto single = [](const CharSet& s) { return s.size() == 1 && s[0].first == s[0].second; };
    const bool negated = ++i < p.size() && p[i] == '^';
    if (negated) ++i;
    CharSet set;
    while (i < p.size() && p[i] != ']') {
        CharSet part = atom(i);
        if (single(part) && i + 1 < p.size() && p[i] == '-' && p[i + 1] != ']') {
            size_t after = i + 1;
            const CharSet hi = atom(after);
            if (single(hi)) {   // else, as in [a-\d], the hyphen is a character
                if (hi[0].first < part[0].first) throw invalid_pattern("range out of order in a character class");
                part[0].second = hi[0].first;
                i = after;
            }
        }
        set.insert(set.end(), part.begin(), part.end());
    }
    if (i >= p.size()) throw invalid_pattern("unterminated character class");
    ++i;
    if (negated) return others(std::move(set));
    if (set.empty()) throw unsupported_pattern("empty character class");
    return set;
}

}  // namespace

// The rule for a JSON string that `pattern` matches. The pattern is about the string's characters, so a quote, a backslash
// and a line break are written with their JSON escapes. Without '^' or '$', anything may stand before or after the match.
std::string SchemaConverter::Impl::pattern_to_rule(const std::string& pattern, const std::string& name) {
    // '^' in front and '$' at the end are taken for every alternative: "^a|b$" as "^(a|b)$", which is what is meant by it
    const bool from_start = !pattern.empty() && pattern.front() == '^';
    size_t backslashes = 0;
    while (backslashes + 1 < pattern.size() && pattern[pattern.size() - 2 - backslashes] == '\\') ++backslashes;
    const bool to_end = !pattern.empty() && pattern.back() == '$' && backslashes % 2 == 0;
    std::unordered_map<std::string, std::string> sub_rule_ids;

    size_t i = 0;
    size_t length = pattern.length();
    int paren_depth = 0;
    bool ended = false;   // the present alternative has had its '$'

    using literal_or_rule = std::pair<std::string, bool>;
    auto to_rule = [&](const literal_or_rule& ls) {
        auto is_literal = ls.second;
        auto s = ls.first;
        return is_literal ? "\"" + s + "\"" : s;
    };
    std::function<literal_or_rule()> transform = [&]() -> literal_or_rule {
        std::vector<literal_or_rule> seq;

        const auto get_dot = [&]() { return add_rule("dot", json_char_rule(others(dotall ? CharSet{} : CharSet{{'\n', '\n'}, {'\r', '\r'}}))); };

        // Joins the sequence, merging consecutive literals together.
        auto join_seq = [&]() {
            std::vector<literal_or_rule> ret;

            std::string literal;
            auto flush_literal = [&]() {
                if (literal.empty()) return false;
                ret.emplace_back(literal, true);
                literal.clear();
                return true;
            };

            for (const auto& item : seq) {
                auto is_literal = item.second;
                if (is_literal) {
                    literal += item.first;
                } else {
                    flush_literal();
                    ret.push_back(item);
                }
            }
            flush_literal();

            std::vector<std::string> results;
            results.reserve(ret.size());
            for (const auto& item : ret) results.push_back(to_rule(item));
            return std::make_pair(join(results, " "), false);
        };

        bool last_quantified = false;
        const auto anything = [&]() {
            seq.emplace_back(prim("char") + "*", false);
            last_quantified = true;
        };
        const auto begin_alternative = [&]() {
            last_quantified = false;
            if (paren_depth > 0) return;
            if (i < length && pattern[i] == '^') i++;
            else if (!from_start) anything();
        };
        const auto end_alternative = [&]() {
            if (paren_depth == 0 && !ended && !to_end) anything();
            ended = false;
        };
        auto parse_nonneg_int = [](const std::string& s, int& out) -> bool {
            if (s.empty()) return false;
            for (char ch : s) {
                if (ch < '0' || ch > '9') return false;
            }
            try {
                size_t pos = 0;
                int v = std::stoi(s, &pos);
                if (pos != s.size() || v < 0) return false;
                out = v;
                return true;
            } catch (const std::logic_error&) {
                return false;
            }
        };

        begin_alternative();
        while (i < length) {
            char c = pattern[i];
            if (ended && c != '|') throw unsupported_pattern("anchor inside the pattern");
            if (c == '.') {
                seq.emplace_back(get_dot(), false);
                last_quantified = false;
                i++;
            } else if (c == '(') {
                i++;
                if (i < length && pattern[i] == '?') {
                    if (i + 1 < length && pattern[i + 1] == ':') {
                        i += 2;   // skip "?:" for non-capturing group, treat as regular group
                    } else {
                        // lookaround, named group, inline flags, ...
                        throw unsupported_pattern("unsupported group syntax");
                    }
                }
                paren_depth++;
                if (paren_depth > kMaxPatternDepth) throw unsupported_pattern("pattern nesting too deep");
                seq.emplace_back("(" + to_rule(transform()) + ")", false);
                last_quantified = false;
            } else if (c == ')') {
                i++;
                if (paren_depth == 0) throw invalid_pattern("unbalanced parentheses");
                paren_depth--;
                return join_seq();
            } else if (c == '^' || c == '$') {
                if (c == '^' || (paren_depth > 0 && i + 1 < length)) throw unsupported_pattern("anchor inside the pattern");
                ended = true;
                i++;
            } else if (c == '[') {
                seq.emplace_back(json_char_rule(pattern_class(pattern, i)), false);
                last_quantified = false;
            } else if (c == '|') {
                end_alternative();
                seq.emplace_back("|", false);
                i++;
                begin_alternative();
            } else if (c == '*' || c == '+' || c == '?') {
                if (seq.empty() || (!seq.back().second && seq.back().first == "|") || last_quantified) {
                    throw invalid_pattern("nothing to repeat");
                }
                seq.back() = std::make_pair(to_rule(seq.back()) + c, false);
                i++;
                // Full-string language is identical for lazy quantifiers (*?, +?, ??); consume the modifier.
                if (i < length && pattern[i] == '?') i++;
                last_quantified = true;
            } else if (c == '{') {
                std::string curly_brackets = std::string(1, c);
                i++;
                while (i < length && pattern[i] != '}') {
                    curly_brackets += pattern[i];
                    i++;
                }
                if (i >= length) throw unsupported_pattern("unterminated curly brackets");
                curly_brackets += '}';
                i++;
                auto nums = split(curly_brackets.substr(1, curly_brackets.length() - 2), ",");
                int min_times = 0;
                int max_times = (std::numeric_limits<int>::max)();
                if (nums.size() != 1 && nums.size() != 2) {
                    throw unsupported_pattern("wrong number of values in curly brackets");
                }
                if (nums.size() == 1) {
                    if (!parse_nonneg_int(nums[0], min_times)) {
                        throw unsupported_pattern("invalid number in curly brackets");
                    }
                    max_times = min_times;
                } else {
                    if (!parse_nonneg_int(nums[0], min_times)) {
                        throw unsupported_pattern("invalid number in curly brackets");
                    }
                    if (!nums[1].empty() && !parse_nonneg_int(nums[1], max_times)) {
                        throw unsupported_pattern("invalid number in curly brackets");
                    }
                }
                if (min_times > max_times) {
                    throw invalid_pattern("repetition minimum exceeds maximum");
                }
                if (seq.empty() || (!seq.back().second && seq.back().first == "|") || last_quantified) {
                    throw invalid_pattern("nothing to repeat");
                }
                auto& last = seq.back();
                auto& sub = last.first;
                auto sub_is_literal = last.second;

                if (!sub_is_literal) {
                    std::string& sub_id = sub_rule_ids[sub];
                    if (sub_id.empty()) {
                        sub_id = add_rule(name + "-" + std::to_string(sub_rule_ids.size()), sub);
                    }
                    sub = sub_id;
                }
                seq.back().first = build_repetition(sub_is_literal ? "\"" + sub + "\"" : sub, min_times, max_times, "");
                seq.back().second = false;
                if (i < length && pattern[i] == '?') i++;
                last_quantified = true;
            } else {
                // One character per entry so any following quantifier binds only to it; join_seq() merges consecutive
                // unquantified literals.
                CharSet set;
                if (c == '\\') {
                    set = pattern_escape(pattern, i, /* in_class */ false);
                } else {
                    const uint32_t cp = pattern_char(pattern, i);
                    set = {{cp, cp}};
                }
                if (set.size() == 1 && set[0].first == set[0].second) {
                    const std::string quoted = JsonValue::quote(cpt_to_utf8(set[0].first));
                    const std::string literal = gbnf_format_literal(quoted.substr(1, quoted.size() - 2));
                    seq.emplace_back(literal.substr(1, literal.size() - 2), true);
                } else {
                    seq.emplace_back(json_char_rule(set), false);
                }
                last_quantified = false;
            }
        }
        end_alternative();
        return join_seq();
    };

    auto rule = to_rule(transform());
    if (paren_depth != 0) throw invalid_pattern("unbalanced parentheses");

    return add_rule(name, "\"\\\"\" (" + rule + ") \"\\\"\"");
}

// A rule that matches a JSON string that is none of the provided strings.
std::string SchemaConverter::Impl::not_strings(const std::vector<std::string>& strings) {
    std::vector<std::string> encoded;
    encoded.reserve(strings.size());
    for (const auto& s : strings) {
        std::string q = JsonValue::quote(s);
        encoded.push_back(q.substr(1, q.size() - 2));
    }
    Trie trie(encoded);

    std::string char_rule = prim("char");
    std::ostringstream out;
    if (trie.nodes[0].children.empty()) {
        out << "[\"] " << char_rule << (trie.nodes[0].pattern >= 0 ? "+" : "*") << " [\"]";
        return out.str();
    }

    out << "[\"] ( ";
    std::function<void(size_t, bool, int)> walk = [&](size_t idx, bool after_bs, int hex_rem) {
        const auto& node = trie.nodes[idx];
        std::string rejects;
        bool has_backslash_child = false;
        bool first = true;
        for (const auto& kv : node.children) {
            const uint32_t cp = kv.first;
            const size_t child = kv.second;
            const std::string c = class_char(cp);
            if (!after_bs && hex_rem == 0) {
                if (cp == '\\') has_backslash_child = true;
                else if (cp != '"' && cp >= 0x20 && cp != 0x7F) rejects += c;
            }
            if (first) first = false;
            else out << " | ";
            out << "[" << c << "]";
            if (!after_bs && hex_rem == 0 && cp == '\\') {
                out << " (";
                walk(child, true, 0);
                out << ")";
            } else if (after_bs && cp == 'u') {
                out << " (";
                walk(child, false, 4);
                out << ")";
            } else if (hex_rem > 1) {
                out << " (";
                walk(child, false, hex_rem - 1);
                out << ")";
            } else if (!trie.nodes[child].children.empty()) {
                out << " (";
                walk(child, false, 0);
                out << ")";
                if (trie.nodes[child].pattern < 0) out << "?";
            } else {
                out << " " << char_rule << "+";
            }
        }
        if (after_bs) {
            std::string rem_esc;
            for (char ec : std::string_view("\"\\bfnrt")) {
                if (node.children.find((uint32_t) (unsigned char) ec) == node.children.end()) {
                    rem_esc += class_char((uint32_t) (unsigned char) ec);
                }
            }
            if (!rem_esc.empty()) out << " | [" << rem_esc << "] " << char_rule << "*";
            if (node.children.find((uint32_t) 'u') == node.children.end()) {
                out << " | \"u\" [0-9a-fA-F]{4} " << char_rule << "*";
            }
        } else if (hex_rem > 0) {
            std::string rem_hex;
            for (char hc : std::string_view("0123456789abcdefABCDEF")) {
                if (node.children.find((uint32_t) (unsigned char) hc) == node.children.end()) {
                    rem_hex += hc;
                }
            }
            if (!rem_hex.empty()) {
                out << " | [" << rem_hex << "]";
                if (hex_rem > 1) out << " [0-9a-fA-F]{" << (hex_rem - 1) << "}";
                out << " " << char_rule << "*";
            }
        } else if (!node.children.empty()) {
            if (has_backslash_child) {
                out << " | [^\"\\\\\\x7F\\x00-\\x1F" << rejects << "] " << char_rule << "*";
            } else {
                out << " | ([^\"\\\\\\x7F\\x00-\\x1F" << rejects << "] | [\\\\] ([\"\\\\bfnrt] | \"u\" [0-9a-fA-F]{4})) "
                    << char_rule << "*";
            }
        }
    };
    walk(0, false, 0);

    out << " )";
    if (trie.nodes[0].pattern < 0) out << "?";
    out << " [\"]";
    return out.str();
}

std::string SchemaConverter::Impl::resolve_ref(const SchemaNode& schema) {
    if (!schema.target) {
        errors.push_back("Unresolved $ref " + schema.ref);
        return "";
    }
    auto existing = ref_rule_names.find(schema.target);
    if (existing != ref_rule_names.end()) return existing->second;

    auto it = schema.ref.find('#');
    std::string ref_fragment = it != std::string::npos ? schema.ref.substr(it + 1) : schema.ref;
    std::string base = "ref" + sanitize(ref_fragment);
    std::string chosen = base;
    if (rules.find(chosen) != rules.end() || reserved_ref_names.count(chosen)) {
        int suffix = 0;
        while (rules.find(base + std::to_string(suffix)) != rules.end() ||
               reserved_ref_names.count(base + std::to_string(suffix))) {
            ++suffix;
        }
        chosen = base + std::to_string(suffix);
    }
    ref_rule_names[schema.target] = chosen;
    reserved_ref_names.insert(chosen);
    std::string actual = visit(*schema.target, chosen);
    ref_rule_names[schema.target] = actual;
    if (actual != chosen) reserved_ref_names.erase(chosen);
    return actual;
}

}  // namespace basalt::program::grammar
