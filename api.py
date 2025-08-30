import json
import os
import time
from typing import Dict, List

import requests
from loguru import logger

from config import (
    API_URL,
    HEADERS,
    PARAMS,
    LOG_FILE_PATH,
    FILE_REVISION,
    API_UPLOAD_URL,
    SYNC_PERIOD,
    LOCAL_FILES_PATH,
    CLOUD_STORAGE_DIR_NAME,
    API_DOWNLOAD_URL,
    IGNORE_FILES,
)

logger.add(LOG_FILE_PATH, rotation="10 MB", retention="10 days", compression="zip")


def write_json_obj(file_name, data):
    """Функция принимает на вход словарь и записывает его в файл"""
    try:
        with open(file_name, "w", encoding="utf-8") as file:
            file.write(json.dumps(data, ensure_ascii=False, indent=4))
    except Exception as exc:
        logger.error(f"Ошибка записи в файл {file_name}: {exc}")


def read_json_obj(file_path) -> List[Dict] | Dict | None:
    """Обычная функция для чтения json-файла, которая возвращает словарь"""
    try:
        with open(file_path, "r", encoding="utf-8") as file:
            return json.loads(file.read())
    except Exception as exc:
        logger.error(f"Ошибка чтения файла {file_path}: {exc}")
        return None


def get_cloud_list_folder(url, headers, params) -> List[Dict] | None:
    """Функция получает метаинформацию всех файлов и папок, указанных в параметрах месте из облака"""
    response = requests.get(url, headers=headers, params=params)
    if response.status_code == 200:
        data = response.json()
        items = data.get("_embedded").get("items")
        if items:
            return items
        else:
            logger.info("Не найдено файлов в облачном хранилище")
            return []
    else:
        logger.error(
            f"Ошибка получения списка файлов: {response.status_code} {response.text}"
        )
        return None


def get_latest_data(data_1, data_2) -> Dict:
    """Функция для определения самой свежей версии файла"""
    try:
        revision_1 = data_1["revision"]
        revision_2 = data_2["revision"]

        return data_1 if revision_1 > revision_2 else data_2
    except Exception as exc:
        logger.error(
            f"Возникла непредвиденная ошибка при получения свежей ревизии: {exc}"
        )
        return {}


def get_changes(data_1, data_2) -> List[Dict]:
    """
    Функция находит 2 значения с одинаковым названием файла, далее сравнивает их дату изменения и размер файла
    и возвращает полную информацию о файле
    """
    data = []
    try:
        for item_1 in data_1:
            for item_2 in data_2:
                if item_1["name"] == item_2["name"]:
                    if not (item_1["revision"] == item_2["revision"]) and (
                        item_1["size"] == item_2["size"]
                    ):
                        latest_version = get_latest_data(item_1, item_2)
                        if latest_version:
                            data.append(latest_version)
                        else:
                            return []
        if data:
            logger.info(f"Найдено {len(data)} файлов для синхронизации")
            return data
    except Exception as exc:
        logger.error(
            f"Возникла непредвиденная ошибка при сравнения списков с метаинформацией о файлах {exc}"
        )
    return []


def overwrite(file_name, data) -> bool:
    """Функция для определения: записывается ли файл, либо перезаписывается"""
    for item in data:
        if file_name in item.values():
            return True
    return False


def get_download_link(url, headers, cloud_path) -> str | None:
    """Функция возвращает ссылку для загрузки файла в локальное хранилище"""
    params = {"path": cloud_path}
    response = requests.get(url, headers=headers, params=params)

    if response.status_code == 200:
        href = response.json().get("href")
        logger.info(f"Получена ссылка для скачивания '{cloud_path}'")
        return href
    else:
        logger.error(
            f"Ошибка получения ссылки для скачивания '{cloud_path}': {response.status_code} {response.text}"
        )
        return None


def download_file(download_url, headers, download_file_path, local_path, metainfo_data):
    """Функция загружает файл из облака"""
    download_link = get_download_link(download_url, headers, download_file_path)

    response = requests.get(download_link)
    if response.status_code == 200:
        os.makedirs(os.path.dirname(local_path), exist_ok=True)

        if overwrite(download_file_path.split("/")[1], metainfo_data):
            text = f"Файл {download_file_path.split("/")[1]} успешно перезаписан."
        else:
            text = f"Файл {download_file_path.split("/")[1]} успешно записан."

        with open(local_path, "wb") as file:
            file.write(response.content)
            logger.info(text)
        return True
    else:
        logger.error(
            f"Ошибка получения ссылки для скачивания '{download_file_path.split("/")[1]}': {response.status_code} {response.text}"
        )
        return False


def get_upload_link(url, headers, cloud_path):
    """Функция возвращает ссылку для загрузки файла в облачное хранилище"""
    params = {"path": cloud_path, "overwrite": "true"}
    response = requests.get(url, headers=headers, params=params)

    if response.status_code == 200:
        href = response.json().get("href")
        logger.info(f"Получена ссылка для загрузки '{cloud_path}'")
        return href
    else:
        logger.error(
            f"Ошибка получения ссылки для загрузки '{cloud_path}': {response.status_code} {response.text}"
        )
        return None


def upload_file(upload_url, headers, upload_file_path, local_path, metainfo_data):
    """Функция загружает файл в облако"""
    if not os.path.isfile(local_path):
        logger.error(f"Локальный файл '{local_path}' не найден!")
        return False

    upload_link = get_upload_link(upload_url, headers, upload_file_path)
    if not upload_link:
        return False

    if overwrite(upload_file_path, metainfo_data):
        text = f"Файл {upload_file_path.split("/")[1]} успешно перезаписан."
    else:
        text = f"Файл {upload_file_path.split("/")[1]} успешно записан."

    with open(local_path, "rb") as file:
        response = requests.put(upload_link, data=file)

        if response.status_code == 201:
            logger.info(text)
            return True
        else:
            logger.error(
                f"Ошибка загрузки файла '{local_path.split("/")[1]}': {response.status_code} {response.text}"
            )
            return False


def create_local_files_metainfo(local_files, folder_path, revision_data) -> List[Dict]:
    """Функция для создания списка с метаданными для локальных файлов"""
    result = []

    try:
        for file in local_files:
            file_path = os.path.join(folder_path, file)
            stat = os.stat(file_path)
            size = stat.st_size
            item = {
                "type": "file",
                "name": file,
                "size": size,
                "revision": revision_data.get(file, 0),
            }
            result.append(item)

        return result
    except Exception as exc:
        logger.error(
            f"Возникла непредвиденная ошибка при создании списка с метаданными для локальных файлов: {exc}"
        )
    finally:
        return result


def create_metainfo(data: List[Dict]) -> List[Dict]:
    """Функция для создания списка с нужными полями из метаданных, полученных с облачного хранилища"""
    result = []

    try:
        for item in data:
            info = {
                "type": item["type"],
                "name": item["name"],
                "size": item["size"],
                "revision": item["revision"],
            }
            result.append(info)
        return result
    except Exception as exc:
        logger.error(
            f"Возникла непредвиденная ошибка при создании списка с метаданными, полученных с облачного хранилища: {exc}"
        )
    finally:
        return result


def get_local_files(local_folder_path, ignore_files) -> set | None:
    """Функция возвращает список локальных файлов в папке"""
    try:
        local_files = (
            set(os.listdir(local_folder_path))
            if os.path.exists(local_folder_path)
            else set()
        )

        for file in local_files.copy():
            if file.lower() in ignore_files or file.startswith("."):
                local_files.remove(file)

        return local_files
    except Exception as exc:
        logger.error(
            f"Возникла непредвиденная ошибка при получении списка локальных файлов: {exc}"
        )
        return None


def set_revision(
    cur_revision_data: str, local_files, cloud_data, set_new_value=False
) -> Dict:
    """Функция устанавливает ревизию для локальных файлов, если файлы новые - то берётся ревизия из облака, если в облаке нет этого файла - то нулевое значение"""
    result = {}
    try:
        if not os.path.exists(cur_revision_data):
            result = {
                file_name: cloud_data.get(file_name, {}).get("revision", 0)
                for file_name in local_files
            }
            write_json_obj(cur_revision_data, result)
        local_files_revision = read_json_obj(cur_revision_data)

        for file_name in local_files:
            cloud_file_revision = cloud_data.get(file_name, {}).get("revision", 0)
            if not set_new_value:
                result[file_name] = local_files_revision.get(
                    file_name, cloud_file_revision
                )
            else:
                result[file_name] = cloud_file_revision
    except Exception as exc:
        logger.error(
            f"Возникла непредвиденная ошибка при установки ревизии для файла: {exc}"
        )
    finally:
        return result


def synchronize_folder(
    local_folder_path,
    url,
    headers,
    params,
    cloud_folder_name,
    download_url,
    upload_url,
    cur_revision_data,
    ignore_files,
):
    """Функция для синхронизации локальной папки с папкой из облачного хранилища"""

    try:
        list_folder = get_cloud_list_folder(
            url, headers, params
        )  # получаем список с полными метаданными каждого файла
        list_folder = create_metainfo(
            list_folder
        )  # отбираем только нужные нам поля с данными файлов
        local_files = get_local_files(
            local_folder_path, ignore_files
        )  # получаем список локальных файлов в папке для синхронизации с облаком

        cloud_files = (
            {item["name"]: item for item in list_folder if item["type"] == "file"}
            if list_folder
            else {}
        )  # получаем словарь для удобства {<имя файла>: <данные>}
        revision_data = set_revision(cur_revision_data, local_files, cloud_files)
        local_files_info = create_local_files_metainfo(
            local_files, local_folder_path, revision_data
        )  # получаем метаданные для локальных файлов

        local_files_data = (
            {item["name"]: item for item in local_files_info if item["type"] == "file"}
            if local_files_info
            else {}
        )  # получаем словарь для удобства {<имя файла>: <данные>}
        modified_files = get_changes(
            local_files_info, list_folder
        )  # получаем список изменённых файлов
        modified_files_data = (
            {item["name"]: item for item in modified_files if item["type"] == "file"}
            if modified_files
            else {}
        )  # получаем словарь для удобства {<имя файла>: <данные>}

        if local_files_info == list_folder and local_files == set(
            cloud_files.keys()
        ):  # если локальные метаданные совпадают с облачными и локальные файлы совпадают с облачными, то выходим
            return

        for cloud_file_name, cloud_file_info in cloud_files.items():
            cloud_file_path = f"{cloud_folder_name}/{cloud_file_name}"
            local_file_path = os.path.join(local_folder_path, cloud_file_name)

            needs_download = False

            if cloud_file_name not in local_files:
                needs_download = True
                logger.info(
                    f"Файл '{cloud_file_name}' отсутствует локально — скачиваем"
                )
            else:
                for m_file_name, m_file_info in modified_files_data.items():
                    if (cloud_file_name == m_file_name) and (
                        cloud_file_info["revision"] == m_file_info["revision"]
                    ):
                        needs_download = True
                        logger.info(
                            f"Файл '{cloud_file_name}' изменён в облаке — обновляем локальную копию"
                        )
                        break

            if needs_download:
                download_file(
                    download_url,
                    headers,
                    cloud_file_path,
                    local_file_path,
                    local_files_info,
                )

        for local_file_name, local_file_info in local_files_data.items():
            cloud_file_path = f"{cloud_folder_name}/{local_file_name}"
            local_file_path = os.path.join(local_folder_path, local_file_name)

            needs_upload = False

            if local_file_name not in cloud_files:
                needs_upload = True
                logger.info(
                    f"Файл '{local_file_name}' отсутствует в облаке — загружаем"
                )
            else:
                for m_file_name, m_file_info in modified_files_data.items():
                    if (local_file_name == m_file_name) and (
                        local_file_info["revision"] == m_file_info["revision"]
                    ):
                        needs_upload = True
                        logger.info(
                            f"Файл '{local_file_name}' изменён локально — загружаем обновлённую копию"
                        )
                        break

            if needs_upload:
                upload_file(
                    upload_url, headers, cloud_file_path, local_file_path, list_folder
                )

        new_local_files = get_local_files(local_folder_path, ignore_files)
        new_cloud_data = {
            item["name"]: item
            for item in get_cloud_list_folder(url, headers, params)
            if item["type"] == "file"
        }
        new_data = set_revision(
            cur_revision_data, new_local_files, new_cloud_data, set_new_value=True
        )
        write_json_obj(cur_revision_data, new_data)
    except Exception as exc:
        logger.error(
            f"Возникла непредвиденная ошибка при синхронизации с облаком: {exc}"
        )


if __name__ == "__main__":
    logger.info(
        f"Программа синхронизации файлов начинает работу с директорией {LOCAL_FILES_PATH}"
    )
    while True:
        time.sleep(SYNC_PERIOD)
        synchronize_folder(
            LOCAL_FILES_PATH,
            API_URL,
            HEADERS,
            PARAMS,
            CLOUD_STORAGE_DIR_NAME,
            API_DOWNLOAD_URL,
            API_UPLOAD_URL,
            FILE_REVISION,
            IGNORE_FILES,
        )
