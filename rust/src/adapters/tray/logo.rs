//! The app's logo, drawn from the real usage.
//!
//! For one provider: its pixel mascot over two bars, the session's and the week's, filled as far as that usage is. For a view of
//! both providers (split, stats...) there is no room for two mascots, and a mascot would only say which of them: four bars, the
//! session's and the week's of each, in each one's own colours (Claude's orange and gold, Codex's blue and violet). A bar turns
//! yellow or red past the same thresholds as the screens.
//!
//! It is drawn on a 16 x 16 grid and every size is that grid scaled by a whole number, so the pixels stay sharp from the 16 px of
//! a title bar to the 256 px of the file explorer. It is the same drawing as the Python app's (`geekmagic/adapters/tray/logo.py`).

use super::icons::Rgba;
use crate::core::alerts::{bar_state, BarState};
use crate::core::themes::{hex, theme_for_title, Rgb, BG, INK};

const TRACK: Rgb = hex("#4A3F4D"); // the bars' empty part, as on the screens
const WARN: Rgb = hex("#FFD23F"); // past the thresholds the bar changes colour, as on the screens
const CRIT: Rgb = hex("#FF2D55");
pub const CELLS: usize = 14; // a bar is 14 grid cells long: 1 % of usage is 0.14 of a cell

/// What is drawn for a provider: its title (which picks the mascot and the colours), session % and week % (None: not read yet).
pub type Reading = (String, Option<f64>, Option<f64>);

const SINGLE_BARS: [i32; 2] = [10, 13]; // top row of the session and the week bar under one mascot
const BOTH_BARS: [i32; 4] = [3, 6, 9, 12]; // top rows of the four bars of a view of both providers

/// How many of a bar's cells `pct` fills: none for no reading or for 0, at least one for anything above.
pub fn filled_cells(pct: Option<f64>) -> usize {
    match pct {
        Some(p) if p > 0.0 => ((CELLS as f64 * p.min(100.0) / 100.0).round() as usize).max(1),
        _ => 0,
    }
}

fn bar(image: &mut Rgba, top: i32, pct: Option<f64>, accent: Rgb) {
    let color = match bar_state(pct) {
        BarState::Ok => accent,
        BarState::Warn => WARN,
        BarState::Crit => CRIT,
    };
    let cells = filled_cells(pct);
    for y in [top, top + 1] {
        for x in 0..CELLS {
            image.put(1 + x as i32, y, if x < cells { color } else { TRACK });
        }
    }
}

/// The logo at 16 x 16, one grid cell per pixel (transparent corners). One reading: that provider's mascot and its two bars.
/// Two or more: four bars, two per provider (the first two providers).
pub fn draw_logo(readings: &[Reading]) -> Rgba {
    let mut image = Rgba::new(16, 16);
    image.rect(0, 0, 15, 15, BG);
    for (x, y) in [(0, 0), (1, 0), (0, 1), (14, 0), (15, 0), (15, 1), (0, 14), (0, 15), (1, 15), (15, 14), (14, 15), (15, 15)] {
        image.clear(x, y); // rounded corners
    }
    if let [(title, session, weekly)] = readings {
        let theme = theme_for_title(title);
        for (row, line) in theme.bitmap.iter().enumerate() {
            for (col, ch) in line.chars().enumerate() {
                if ch != '0' {
                    // the mascot: 14 x 8, in the top half
                    image.put(1 + col as i32, 1 + row as i32, if ch == '1' { theme.body } else { INK });
                }
            }
        }
        bar(&mut image, SINGLE_BARS[0], *session, theme.current);
        bar(&mut image, SINGLE_BARS[1], *weekly, theme.weekly);
        return image;
    }
    let mut tops = BOTH_BARS.into_iter();
    for (title, session, weekly) in readings.iter().take(2) {
        let theme = theme_for_title(title);
        bar(&mut image, tops.next().unwrap_or(0), *session, theme.current);
        bar(&mut image, tops.next().unwrap_or(0), *weekly, theme.weekly);
    }
    image
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::core::themes::{CLAUDE, CODEX};

    fn px(image: &Rgba, x: usize, y: usize) -> [u8; 4] {
        let i = (y * image.w + x) * 4;
        [image.px[i], image.px[i + 1], image.px[i + 2], image.px[i + 3]]
    }

    fn opaque(c: Rgb) -> [u8; 4] {
        [c.0, c.1, c.2, 255]
    }

    fn row(image: &Rgba, top: usize) -> Vec<[u8; 4]> {
        (0..CELLS).map(|x| px(image, 1 + x, top)).collect()
    }

    fn reading(title: &str, session: f64, weekly: f64) -> Reading {
        (title.to_string(), Some(session), Some(weekly))
    }

    #[test]
    fn cells_follow_the_percentage() {
        let cells: Vec<usize> = [None, Some(0.0), Some(0.1), Some(1.0), Some(50.0), Some(99.0), Some(100.0), Some(150.0)].map(filled_cells).to_vec();
        assert_eq!(cells, [0, 0, 1, 1, 7, 14, 14, 14]);
    }

    #[test]
    fn one_provider_is_a_mascot_over_two_bars_filled_as_far_as_the_usage() {
        let image = draw_logo(&[reading("Claude", 50.0, 20.0)]);
        let track = opaque(TRACK);
        let want = |filled: usize, color: Rgb| -> Vec<[u8; 4]> { (0..CELLS).map(|x| if x < filled { opaque(color) } else { track }).collect() };
        assert_eq!(row(&image, 10), want(7, CLAUDE.current), "the session bar: half");
        assert_eq!(row(&image, 13), want(3, CLAUDE.weekly), "the week bar: a fifth");
        assert_eq!(row(&image, 10), row(&image, 11), "each bar is two rows tall");
        assert_eq!(px(&image, 4, 2), opaque(CLAUDE.body), "the mascot is there");
        assert_eq!(px(&image, 0, 0)[3], 0, "rounded corners are transparent");
    }

    #[test]
    fn without_a_reading_the_bars_are_empty() {
        let image = draw_logo(&[("Claude".into(), None, None)]);
        assert_eq!(row(&image, 10), vec![opaque(TRACK); CELLS]);
        assert_eq!(row(&image, 13), vec![opaque(TRACK); CELLS]);
    }

    #[test]
    fn past_the_thresholds_a_bar_turns_yellow_then_red_each_on_its_own() {
        assert_eq!(row(&draw_logo(&[reading("Claude", 72.0, 10.0)]), 10)[0], opaque(WARN));
        assert_eq!(row(&draw_logo(&[reading("Claude", 95.0, 10.0)]), 10)[0], opaque(CRIT));
        assert_eq!(row(&draw_logo(&[reading("Claude", 95.0, 10.0)]), 13)[0], opaque(CLAUDE.weekly));
        assert_eq!(row(&draw_logo(&[reading("Claude", 10.0, 91.0)]), 13)[0], opaque(CRIT));
    }

    #[test]
    fn codex_gets_its_own_mascot_and_colours() {
        let (codex, claude) = (draw_logo(&[reading("Codex", 50.0, 50.0)]), draw_logo(&[reading("Claude", 50.0, 50.0)]));
        assert_ne!(codex.px, claude.px);
        assert_eq!(row(&codex, 10)[0], opaque(CODEX.current));
    }

    #[test]
    fn a_view_of_both_is_four_bars_in_each_providers_colours_and_no_mascot() {
        let image = draw_logo(&[reading("Claude", 50.0, 20.0), reading("Codex", 100.0, 0.0)]);
        assert_eq!(row(&image, 3)[0], opaque(CLAUDE.current), "Claude's session");
        assert_eq!(filled_cells(Some(50.0)), row(&image, 3).iter().filter(|c| **c == opaque(CLAUDE.current)).count());
        assert_eq!(row(&image, 6)[0], opaque(CLAUDE.weekly), "Claude's week");
        assert_eq!(row(&image, 9), vec![opaque(CRIT); CELLS], "Codex's session: full, so red");
        assert_eq!(row(&image, 12), vec![opaque(TRACK); CELLS], "Codex's week: nothing used");
        for top in [3, 6, 9, 12] {
            assert_eq!(row(&image, top), row(&image, top + 1), "each bar is two rows tall");
        }
        assert_eq!(px(&image, 4, 2), opaque(BG), "no mascot above the bars");
        let one = draw_logo(&[reading("Claude", 50.0, 20.0)]);
        assert_ne!(one.px, image.px);
    }

    #[test]
    fn the_both_view_tells_the_providers_apart_by_colour() {
        let image = draw_logo(&[reading("Claude", 30.0, 30.0), reading("Codex", 30.0, 30.0)]);
        assert_ne!(row(&image, 3)[0], row(&image, 9)[0]);
        assert_eq!(row(&image, 9)[0], opaque(CODEX.current));
        assert_eq!(row(&image, 12)[0], opaque(CODEX.weekly));
    }
}
