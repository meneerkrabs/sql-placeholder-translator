import unittest

from sql_placeholders import translate_placeholders

# (label, sql, expected). Where a case has no literal '?' the expectation is
# still spelled out in full: an over-eager translator and a translator that
# stops translating are both failures, and only the full string catches both.
CASES = (
    ("bare placeholders", "SELECT * FROM t WHERE a = ? AND b = ?",
     "SELECT * FROM t WHERE a = %s AND b = %s"),
    ("no placeholders at all", "SELECT 1", "SELECT 1"),
    ("literal keeps its question mark", "SELECT 'why?' , ? FROM t",
     "SELECT 'why?' , %s FROM t"),
    ("doubled quote inside a literal", "SELECT 'it''s ? fine', ? FROM t",
     "SELECT 'it''s ? fine', %s FROM t"),
    ("literal is the whole statement", "SELECT 'a ? b'", "SELECT 'a ? b'"),
    ("quoted identifier", 'SELECT "col?" FROM t WHERE x = ?',
     'SELECT "col?" FROM t WHERE x = %s'),
    ("doubled quote inside an identifier", 'SELECT "we""ird?" , ? FROM t',
     'SELECT "we""ird?" , %s FROM t'),
    ("line comment", "SELECT ? -- what? really?\nFROM t",
     "SELECT %s -- what? really?\nFROM t"),
    ("line comment terminated by newline", "-- ?\nSELECT ?", "-- ?\nSELECT %s"),
    ("block comment", "SELECT /* a ? b */ ? FROM t", "SELECT /* a ? b */ %s FROM t"),
    # The '?' AFTER the inner close is what makes this discriminating: a
    # translator that stops nesting ends the comment at the inner "*/" and
    # turns that '?' into a placeholder.
    ("nested block comment", "SELECT /* a /* n */ ? */ ? FROM t",
     "SELECT /* a /* n */ ? */ %s FROM t"),
    ("unterminated block comment swallows the rest",
     "SELECT ? /* trailing ?", "SELECT %s /* trailing ?"),
    ("dollar-quoted body", "SELECT $$ raw ? body $$, ? FROM t",
     "SELECT $$ raw ? body $$, %s FROM t"),
    ("tagged dollar-quoting", "SELECT $tag$ ? $tag$, ? FROM t",
     "SELECT $tag$ ? $tag$, %s FROM t"),
    # A bare '$' inside the body is what makes this discriminating: a scanner
    # that closes on the next '$' rather than on the tag cuts the body short
    # and starts translating inside it.
    ("dollar body containing a bare dollar", "SELECT $tag$ a $ b ? $tag$, ? FROM t",
     "SELECT $tag$ a $ b ? $tag$, %s FROM t"),
    ("untagged body containing a tagged opener", "SELECT $$ a $tag$ b ? $$, ? FROM t",
     "SELECT $$ a $tag$ b ? $$, %s FROM t"),
    # A lone '$' is not a dollar-quote opener. Postgres positional parameters
    # and bare dollars must not swallow the rest of the statement.
    ("positional parameter is not a dollar quote", "SELECT $1, ? FROM t",
     "SELECT $1, %s FROM t"),
    ("bare dollar is not a dollar quote", "SELECT a $ b, ? FROM t",
     "SELECT a $ b, %s FROM t"),
    # Unterminated constructs swallow the rest, matching the block-comment
    # case above: the SQL is already invalid, and inventing placeholders inside
    # it turns a syntax error into a parameter-count error that reads as ours.
    ("unterminated dollar body swallows the rest", "SELECT ? $$ trailing ?",
     "SELECT %s $$ trailing ?"),
    ("escape string keeps its question mark", r"SELECT E'esc \' ? still', ? FROM t",
     r"SELECT E'esc \' ? still', %s FROM t"),
    ("lowercase escape string", r"SELECT e'? \\ ?', ? FROM t",
     r"SELECT e'? \\ ?', %s FROM t"),
    # Postgres only reads E'...' as an escape string when the E stands alone.
    # The backslash is what makes this discriminating: read as an escape string
    # the whole run is one literal and its '?' survives; read correctly, the
    # run ends at the backslash-quote and the '?' after it IS a placeholder.
    ("an identifier ending in e is not an escape-string prefix",
     r"SELECT ae'a\'?\' b', ? FROM t", r"SELECT ae'a\'%s\' b', %s FROM t"),
    ("bare JSONB operator is not supported",
     "SELECT * FROM t WHERE payload::jsonb ? 'key' AND id = ?",
     "SELECT * FROM t WHERE payload::jsonb %s 'key' AND id = %s"),
    ("mixed", "-- ?\nSELECT 'x?', \"y?\", $$z?$$ /* w? */ FROM t WHERE a = ?",
     "-- ?\nSELECT 'x?', \"y?\", $$z?$$ /* w? */ FROM t WHERE a = %s"),
)


class TranslationTests(unittest.TestCase):
    def test_every_case_translates_exactly(self):
        for label, sql, expected in CASES:
            with self.subTest(label):
                self.assertEqual(translate_placeholders(sql), expected)

    def test_translation_is_idempotent_on_output_without_question_marks(self):
        # %s is not special to the translator, so re-running it on its own
        # output must not double-translate anything.
        for label, sql, expected in CASES:
            with self.subTest(label):
                self.assertEqual(translate_placeholders(expected), expected)

    def test_percent_signs_are_left_alone(self):
        # Escaping % is psycopg's rule, not this function's. If this ever
        # starts rewriting %, every LIKE pattern in the codebase changes
        # meaning silently.
        self.assertEqual(
            translate_placeholders("SELECT * FROM t WHERE n LIKE '%a%' AND b = ?"),
            "SELECT * FROM t WHERE n LIKE '%a%' AND b = %s",
        )

    def test_empty_and_placeholder_only_input(self):
        self.assertEqual(translate_placeholders(""), "")
        self.assertEqual(translate_placeholders("?"), "%s")

    def test_jsonb_operator_is_the_reason_this_is_not_paranoia(self):
        # Postgres' own jsonb key-existence operator IS a bare '?'. Anyone who
        # writes one gets a placeholder instead, which is why the fix is a
        # translator rather than a rule people have to remember.
        self.assertEqual(
            translate_placeholders("SELECT payload ? 'k'"),
            "SELECT payload %s 'k'",
        )
