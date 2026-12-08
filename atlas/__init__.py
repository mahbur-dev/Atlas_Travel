"""Atlas project package.

PyMySQL is used as the MySQL driver so the project installs without compiling
mysqlclient against system MySQL headers (this environment has no root access).
It provides the same DB-API surface Django's MySQL backend expects.
"""
import pymysql

pymysql.install_as_MySQLdb()

__version__ = "0.1.0"
