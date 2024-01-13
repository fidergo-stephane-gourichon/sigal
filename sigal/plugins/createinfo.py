"""Plugin which adds info from the Digikam database to albums and images.

Settings:

- ``createinfo_db_host``: Host name of the database server, or IP address.
- ``createinfo_db_port``: Port number of the database, normally 3306 for MySQL/MariaDB.
- ``createinfo_db_user``: User name for database. It is recommended to create a
  new user which is only allowed to read the tables AlbumRoots, Albums, Images,
  and ImageComments.
- ``createinfo_db_passwort``: Password for database user.
- ``createinfo_db_name``: Database name.
- ``createinfo_album_root``: Name of the album to use in Digikam.

Written by Hans-Joachim Baader <hjb@pro-linux.de>. Public Domain.

"""

import logging, pymysql, os

from sigal import gallery, signals

logger = logging.getLogger(__name__)

global connection
global cursor
global albumrootid
global gpath


def exists(fname):
    try:
        os.stat(fname)
    except Exception:
        return False
    return True


def touch(fname):
    with open(fname, "w", encoding = "utf-8") as f:
        pass


def open_database(settings):
    global connection
    global cursor
    global albumrootid
    global gpath

    connection = pymysql.connect(host = settings.get("createinfo_db_host"),
        port = int(settings.get("createinfo_db_port")),
        user = settings.get("createinfo_db_user"),
        password = settings.get("createinfo_db_password"),
        database = settings.get("createinfo_db_database"))
    try:
        cursor = connection.cursor()
        args = (settings.get("createinfo_album_root"), )
        cursor.execute("select id, specificPath from AlbumRoots where label = %s", args)
        row = cursor.fetchone()
        albumrootid = row[0]
        gpath = row[1]
    except pymysql.Error as e:
        logger.error("Error while connecting to digikam: %s", e)


def create_albuminfo(album):
    try:
        args = (albumrootid, "%" + album.path, )
        logger.info("select icon, caption, relativePath from Albums where albumRoot = %s and relativePath like %s;", args[0], args[1])
        cursor.execute("select icon, caption, relativePath from Albums where albumRoot = %s and relativePath like %s;", args)
        row = cursor.fetchone()
        if row is None:
            return
        logger.info("%s", row)
        filename = gpath + row[2] + "/index.md"
        logger.info("Filename %s", filename)
        if exists(filename):
            return
        if row[0] is None:
            touch(filename)
            return
        args = (row[0], )
        logger.info("select name, album from Images where id = %s;", args[0])
        cursor.execute("select name, album from Images where id = %s;", args)
        img = cursor.fetchone()
        img_name = img[0]
        img_abspath = gpath + row[2] + "/" + img_name
        img_relpath = row[2].lstrip("/")
        logger.info("Searching for %s as %s", img_name, img_abspath)

        # Sometimes the thumbnail source is in a different folder...
        if not exists(img_abspath):
            args = (img[1], )
            logger.info("select relativePath from Albums where id = %s;", args[0])
            cursor.execute("select relativePath from Albums where id = %s;", args)
            alb = cursor.fetchone()
            img_abspath = gpath + alb[0] + "/" + img_name
            img_relpath = alb[0].lstrip("/")
            logger.info("Searching for %s as %s", img_name, img_abspath)
            img_name = alb[0].removeprefix(row[2] + "/") + "/" + img_name

        # Create the index.md file with or without caption
        if row[1] is None:
            with open(filename, "w", encoding = "utf-8") as f:
                f.write(str.format("Thumbnail: {}\n", img_name))
        else:
            with open(filename, "w", encoding = "utf-8") as f:
                f.write(str.format("Thumbnail: {}\n\n{}\n", img_name, row[1]))
        # Images which are excluded from an album can still be used as album thumbnail.
        # So we must make sure that the thumbnail is generated.
        image = gallery.Image(img[0], img_relpath, album.settings)
        dummy = image.thumbnail
    except pymysql.Error as e:
        logger.error("Error while retrieving album data: %s", e)


def create_mediainfo(media):
    try:
        filename = gpath + "/" + media.path
        filename = filename + "/" + media.dst_filename.replace(".jpg", ".md").replace(".JPG", ".md")
        logger.info("Media Filename %s", filename)
        if exists(filename):
            return
        args = (media.dst_filename, )
        logger.info("select id from Images where name = %s and status = 1;", args[0])
        cursor.execute("select id from Images where name = %s and status = 1;", args)
        img = cursor.fetchone()
        args = (img[0], )
        logger.info("select comment from ImageComments where imageid = %s and type = 1;", args[0])
        cursor.execute("select comment from ImageComments where imageid = %s and type = 1;", args)
        cmt = cursor.fetchone()
        if cmt is None:
            comment = ""
        else:
            comment = cmt[0]
        if comment == "binary comment" or comment.startswith("dcraw"):
            comment = ""
        logger.info("select comment from ImageComments where imageid = %s and type = 3;", args[0])
        cursor.execute("select comment from ImageComments where imageid = %s and type = 3;", args)
        title = cursor.fetchone()
        if title is None:
            caption = ""
        else:
            caption = title[0]
        if comment == "" and caption == "":
            touch(filename)
            return
        with open(filename, "w", encoding = "utf-8") as f:
            f.write(str.format("Title: {}\n\n{}\n", caption, comment))
    except pymysql.Error as e:
        logger.error("Error while retrieving media data: %s", e)


def close_database(gallery):
    connection.close()
    return gallery


def register(settings):
    open_database(settings)
    signals.album_initialized.connect(create_albuminfo)
    signals.media_initialized.connect(create_mediainfo)
    signals.gallery_build.connect(close_database)

