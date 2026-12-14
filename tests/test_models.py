import unittest

from stock_fetcher.models import StockImage


class StockImageModelTest(unittest.TestCase):
    def test_model_fields_and_subscript(self):
        img = StockImage(
            id="12345",
            source="pixabay",
            url_page="https://pixabay.com/photos/mountain-12345/",
            url_original="https://pixabay.com/get/12345.jpg",
            url_thumb="https://pixabay.com/get/12345_thumb.jpg",
            title="Alpine Mountain",
            author="photographer_joe",
            width=1920,
            height=1080,
            extra={"views": 500},
        )

        # Attribute access
        self.assertEqual(img.id, "12345")
        self.assertEqual(img.source, "pixabay")
        self.assertEqual(img.url_original, "https://pixabay.com/get/12345.jpg")
        self.assertEqual(img.width, 1920)

        # Subscript access (dict compatibility)
        self.assertEqual(img["id"], "12345")
        self.assertEqual(img["source"], "pixabay")
        self.assertEqual(img["url_original"], "https://pixabay.com/get/12345.jpg")
        self.assertEqual(img["url"], "https://pixabay.com/photos/mountain-12345/")

        # .get() access
        self.assertEqual(img.get("title"), "Alpine Mountain")
        self.assertEqual(img.get("nonexistent", "default_val"), "default_val")

        # .to_dict()
        data = img.to_dict()
        self.assertEqual(data["id"], "12345")
        self.assertEqual(data["width"], 1920)
        self.assertIsNone(data["license"])
        self.assertIsNone(data["license_url"])
        self.assertIsNone(data["attribution"])

    def test_license_and_attribution_fields_preserve_extra(self):
        img = StockImage(
            id="ov-1",
            source="openverse",
            url_page="https://example.org/photo/1",
            url_original="https://example.org/photo/1.jpg",
            license="by-nc-nd 2.0",
            license_url="https://creativecommons.org/licenses/by-nc-nd/2.0/",
            attribution='"lake" by barnyz is licensed under CC BY-NC-ND 2.0.',
            extra={"license": "by-nc-nd", "provider": "flickr"},
        )
        self.assertEqual(img.license, "by-nc-nd 2.0")
        self.assertEqual(
            img["license_url"], "https://creativecommons.org/licenses/by-nc-nd/2.0/"
        )
        self.assertIn("CC BY-NC-ND 2.0", img.get("attribution"))
        data = img.to_dict()
        self.assertEqual(data["license"], "by-nc-nd 2.0")
        self.assertEqual(data["extra"]["provider"], "flickr")

    def test_mapping_compatibility_distinguishes_missing_and_null_fields(self):
        image = StockImage(
            id="1",
            source="wikimedia",
            url_page="page",
            url_original="original",
            extra={"views": 5},
        )
        sentinel = object()
        self.assertIsNone(image["license"])
        self.assertIsNone(image.get("license", sentinel))
        self.assertEqual(image.get("url", sentinel), image.url_page)
        self.assertIs(image.get("views", sentinel), sentinel)
        with self.assertRaises(KeyError):
            _ = image["views"]
        self.assertNotIn("url", image.to_dict())
        self.assertEqual(image.to_dict()["extra"], {"views": 5})


if __name__ == "__main__":
    unittest.main()
