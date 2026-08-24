from app.core.apollo.apollo_client import ApolloClient
from app.core.config import settings


def get_value(key):
    """
    :param key:
    :return:
    """
    return get_value_by_app("application", settings.app_name, "default", key)


def get_value_by_app(namespace, app_id, cluster, key):
    """
    :param namespace:
    :param app_id:
    :param cluster:
    :param key:
    :return:
    """
    apollo_config_url = settings.apollo_url
    client = ApolloClient(app_id=app_id, cluster=cluster, config_url=apollo_config_url)
    return client.get_value(key, namespace=namespace)
