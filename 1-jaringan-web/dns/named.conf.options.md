dimas@srv-klinik-kel01:~$ cat /etc/bind/named.conf.options
options {
    directory "/var/cache/bind";

    forwarders {
        8.8.8.8;
        1.1.1.1;
    };

    allow-query { any; };
    dnssec-validation auto;
    listen-on-v6 { any; };
};