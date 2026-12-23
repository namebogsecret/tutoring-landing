# -*- coding: utf-8 -*-
"""S9 23.12: ЖИВОЙ смоук «разбор задания на exam → кнопка репетитора → tutor.podlevskikh.com» на 360×800.

Дополняет test_s9_funnel_smoke_live (там ege-inf-13, oge-math-20): здесь страницы разбора ЕГЭ физика/математика/русский/
информатика, кнопка «тренажёр/репетитор» (utm_medium=zadanie-trainer). Проверяем:
  1) клик кнопки (тап, мобильный контекст) → приёмник tutor, ph (source/exam/subject/task/utm_source) сохранён;
  2) метка пути tpPathSrc = exam|…|экзамен|номер (по ней заявка 30 мин атрибутируется к разбору);
  3) ph переживает живые редиректы tutor: без закрывающего слэша и http:// (301 → https://…/) — query не режется;
  4) нет горизонтального скролла на 360 px;
  5) РЕГРЕСС «потеря метки»: проверяющие функции ловят срез любого ph-ключа, подмену источника и пустой tpPathSrc.
Маяки stats/GoatCounter и POST /lead перехвачены — живые счётчики cta30 не портятся. Нет сети → SKIP;
TUTOR_LIVE_SMOKE=0 отключает."""
import unittest
import urllib.parse

from tests import test_s9_funnel_smoke_live as S

# (страница разбора, ожидаемый экзамен приёмника, номер)
PAGES = (
    ("https://exam.podlevskikh.com/zadanie/ege-physics/7", "ege-physics", 7),
    ("https://exam.podlevskikh.com/zadanie/ege-math/12", "ege-math", 12),
    # ИЗВЕСТНЫЙ ПРОБЕЛ: русскому нет своей посадочной (кнопка ведёт на /exam-prep-online/), PAGE_EXAM приёмника не знает
    # экзамен → tpPathSrc без exam-ключа (источник и номер доходят). Когда посадочная появится — вернуть "ege-russian".
    ("https://exam.podlevskikh.com/zadanie/ege-russian/5", None, 5),
    ("https://exam.podlevskikh.com/zadanie/ege-informatics/2", "ege-informatics", 2),
)
BTN = "a[href*='tutor.podlevskikh.com'][href*='source=exam'][href*='task=']"


def lost_keys(href, final_url):
    """Ключи ph, которые были в ссылке, а на приёмнике пропали или изменились."""
    a, b = S.ph_of(href), S.ph_of(final_url)
    return sorted(k for k, v in a.items() if b.get(k) != v)


def strip_redirect(href):
    """Контрольный «режущий» редирект: тот же адрес без query."""
    return urllib.parse.urlsplit(href)._replace(query="", fragment="").geturl()


class TestPhLossDetectors(unittest.TestCase):
    """Регресс потери метки: сами проверки не должны пропускать срез (иначе смоук зелёный вслепую)."""
    HREF = ("https://tutor.podlevskikh.com/ege-physics/?utm_source=exam.podlevskikh.com&utm_medium=zadanie-trainer"
            "&exam=ege&subject=physics&task=7&source=exam")

    def test_intact(self):
        self.assertEqual(lost_keys(self.HREF, self.HREF), [])
        self.assertEqual(S.src_of(self.HREF), "exam")

    def test_cut_query_detected(self):
        self.assertEqual(lost_keys(self.HREF, strip_redirect(self.HREF)),
                         ["exam", "source", "subject", "task", "utm_source"])

    def test_each_key_loss_detected(self):
        for k in S.PH_KEYS:
            q = {a: b for a, b in S.qs(self.HREF).items() if a != k}
            cut = "https://tutor.podlevskikh.com/ege-physics/?" + urllib.parse.urlencode(q)
            self.assertEqual(lost_keys(self.HREF, cut), [k], k)

    def test_changed_value_detected(self):
        cut = self.HREF.replace("task=7", "task=8")
        self.assertEqual(lost_keys(self.HREF, cut), ["task"])

    def test_source_lost_means_no_src(self):
        self.assertEqual(S.src_of("https://tutor.podlevskikh.com/ege-physics/?exam=ege&task=7"), "")


class TestExamRazborLive(S.TestFunnelSmokeLive):
    test_source_button_to_receiver_keeps_ph = None   # не наследуем чужие кейсы
    test_every_tutor_link_on_source_pages_carries_source = None

    def tap_button(self, ctx, url):
        pg = self.open_source(ctx, url)
        loc = pg.locator(BTN + " >> visible=true")
        self.assertGreater(loc.count(), 0, "кнопки репетитора на разборе нет/не видна на 360px: %s" % url)
        btn = loc.first
        btn.scroll_into_view_if_needed()
        box = btn.bounding_box()
        self.assertIsNotNone(box)
        self.assertGreaterEqual(box["height"], 32, "кнопка слишком мала для тапа: %s" % box)
        self.assertLessEqual(box["x"] + box["width"], S.VIEW["width"] + 1, "кнопка вылезает за 360px: %s" % box)
        return pg, btn, btn.evaluate("e => e.href")

    def test_exam_razbor_to_tutor(self):
        for url, exam, task in PAGES:
            with self.subTest(page=url):
                self.run_case("exam-%s-%d" % (exam or "russian", task), url, BTN, "exam", exam, task)

    def test_ph_survives_tutor_redirects(self):
        """Живые редиректы tutor (без слэша, http→https) не режут query."""
        for url, exam, task in PAGES:
            with self.subTest(page=url):
                ctx, _ = self.ctx()
                try:
                    pg, btn, href = self.tap_button(ctx, url)
                    sp = urllib.parse.urlsplit(href)
                    variants = {
                        "no-slash": sp._replace(path=sp.path.rstrip("/")).geturl(),
                        "http": sp._replace(scheme="http").geturl(),
                    }
                    for name, v in variants.items():
                        dst = ctx.new_page()
                        resp = dst.goto(v, wait_until="domcontentloaded")
                        self.assertLess(resp.status, 400, "%s: %s" % (name, v))
                        dst.wait_for_load_state("networkidle")
                        self.assertEqual(urllib.parse.urlsplit(dst.url).hostname, S.TUTOR, dst.url)
                        self.assertEqual(lost_keys(href, dst.url), [], "%s: ph потерян: %s → %s" % (name, v, dst.url))
                        dst.close()
                finally:
                    ctx.close()

    def test_control_cut_redirect_would_fail(self):
        """Контроль: режущий query адрес на приёмнике даёт «без источника» — значит проверка выше что-то значит."""
        url, exam, task = PAGES[0]
        ctx, _ = self.ctx()
        try:
            pg, btn, href = self.tap_button(ctx, url)
            dst = ctx.new_page()
            dst.goto(strip_redirect(href), wait_until="domcontentloaded")
            dst.wait_for_load_state("networkidle")
            self.assertNotEqual(lost_keys(href, dst.url), [])
            tp = dst.evaluate("() => localStorage.getItem('tpPathSrc') || ''").split("|")
            self.assertNotEqual(tp[0], "exam", "без query источник не должен появиться из воздуха")
        finally:
            ctx.close()


if __name__ == "__main__":
    unittest.main()
