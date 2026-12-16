"""Django database driver compatibility for Windows and Linux deployments.

Use PyMySQL so local Windows setup does not require a C/C++ compiler or
the separately compiled mysqlclient package.
"""
import pymysql

pymysql.install_as_MySQLdb()
