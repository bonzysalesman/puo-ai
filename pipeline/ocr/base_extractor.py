from abc import ABC, abstractmethod

class BaseExtractor(ABC):
    @abstractmethod
    def extract(self, page_num: int):
        """Extract entries from a specific page."""
        pass

    @abstractmethod
    def get_all_entries(self):
        """Extract entries from all assigned pages."""
        pass
