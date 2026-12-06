"""Parámetros de conexión compartidos por las pruebas."""
import os


def connect_args(database):
    """Conexión a MySQL por variables de entorno (valores por defecto: servidor local sin contraseña)."""
    args = dict(user=os.environ.get('MYSQL_USER', 'root'), password=os.environ.get('MYSQL_PASSWORD', ''),
                database=database, charset='utf8mb4', autocommit=True)
    if os.environ.get('MYSQL_SOCKET'):
        args['unix_socket'] = os.environ['MYSQL_SOCKET']
    else:
        args['host'] = os.environ.get('MYSQL_HOST', '127.0.0.1')
        args['port'] = int(os.environ.get('MYSQL_PORT', '3306'))
    return args
