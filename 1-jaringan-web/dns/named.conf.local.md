dimas@srv-klinik-kel01:~$ cat /etc/bind/named.conf.local
//
// Do any local configuration here
//

// Consider adding the 1918 zones here, if they are not used in your
// organization
//include "/etc/bind/zones.rfc1918";


zone "kel01.lab" {
    type master;
    file "/etc/bind/db.kel01.lab";
};