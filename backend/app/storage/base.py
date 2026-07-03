from abc import ABC, abstractmethod


class StorageService(ABC):
    @abstractmethod
    def save(self, path: str, content: bytes) -> str:
        pass

    @abstractmethod
    def read(self, path: str) -> bytes:
        pass

    @abstractmethod
    def delete(self, path: str) -> None:
        pass

    @abstractmethod
    def exists(self, path: str) -> bool:
        pass

    def generate_presigned_put(self, path: str, content_type: str | None = None) -> str:
        """URL presigned để client PUT trực tiếp lên storage. Local không hỗ trợ."""
        raise NotImplementedError("Presigned upload not supported by this storage backend")

    def generate_presigned_get(self, path: str) -> str:
        """URL presigned để tải file. Local không hỗ trợ."""
        raise NotImplementedError("Presigned download not supported by this storage backend")
