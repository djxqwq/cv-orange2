from netifaces import AF_INET, ifaddresses, interfaces


def get_ip():
    """
    获取本机 ip
    :return:
    """
    for interface in interfaces():
        addresses = [i["addr"] for i in ifaddresses(interface).setdefault(AF_INET, [])]
        if len(addresses) > 0:
            temp = " ".join(addresses)
            if temp != "127.0.0.1":
                return temp
    return "127.0.0.1"
