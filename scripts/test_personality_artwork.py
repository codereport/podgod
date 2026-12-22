import tempfile
import unittest
from pathlib import Path

from PIL import Image

from scripts.personality_artwork import check_artwork_variants, variant_paths, write_artwork_variants


class PersonalityArtworkTests(unittest.TestCase):
    def test_generates_three_small_rgb_copies_without_changing_the_master(self):
        with tempfile.TemporaryDirectory() as directory:
            master = Path(directory) / "example-person.png"
            output_dir = Path(directory) / "copies"
            Image.new("RGB", (3000, 3000), (120, 40, 210)).save(master)
            original = master.read_bytes()
            paths = write_artwork_variants(master, output_dir)
            self.assertEqual(master.read_bytes(), original)
            for path, size in zip(paths, (256, 512, 1024)):
                with Image.open(path) as copy:
                    self.assertEqual(copy.format, "WEBP")
                    self.assertEqual(copy.size, (size, size))
                    self.assertEqual(copy.mode, "RGB")
                self.assertLess(path.stat().st_size, len(original))
            self.assertEqual(check_artwork_variants(master, output_dir), [])
            modified = [path.stat().st_mtime_ns for path in paths]
            self.assertEqual(write_artwork_variants(master, output_dir), paths)
            self.assertEqual([path.stat().st_mtime_ns for path in paths], modified)

    def test_replacement_uses_new_urls_and_preserves_copies_for_cached_catalogs(self):
        with tempfile.TemporaryDirectory() as directory:
            master = Path(directory) / "example-person.png"
            output_dir = Path(directory) / "copies"
            Image.new("RGB", (1200, 1200), (120, 40, 210)).save(master)
            previous = write_artwork_variants(master, output_dir)
            previous_bytes = [path.read_bytes() for path in previous]
            Image.new("RGB", (1200, 1200), (40, 210, 120)).save(master)
            self.assertNotEqual(variant_paths(master, output_dir), previous)
            self.assertEqual(len(check_artwork_variants(master, output_dir)), 3)
            current = write_artwork_variants(master, output_dir)
            self.assertNotEqual(current, previous)
            self.assertEqual([path.read_bytes() for path in previous], previous_bytes)
            current[0].unlink()
            self.assertEqual(len(check_artwork_variants(master, output_dir)), 1)
            self.assertEqual(write_artwork_variants(master, output_dir), current)
            self.assertEqual(check_artwork_variants(master, output_dir), [])


if __name__ == "__main__":
    unittest.main()
