import os, re, sys, tarfile
p = sys.argv[1]
s = open(p, encoding="utf-8").read()
js = """<script>
(function(){
  if(!location.hash) location.hash="#debug";
  ['toLocaleTimeString','toLocaleString','toLocaleDateString'].forEach(function(n){
    var o=Date.prototype[n];
    Date.prototype[n]=function(l,p){return o.call(this,'en-US',p);};
  });
  var D=Intl.DateTimeFormat;
  Intl.DateTimeFormat=function(l,p){return new D('en-US',p);};
  Intl.DateTimeFormat.prototype=D.prototype;
  Intl.DateTimeFormat.supportedLocalesOf=D.supportedLocalesOf;
})();
</script>"""
s2 = re.sub(r"(<head[^>]*>)", lambda m: m.group(1) + js, s, count=1, flags=re.I)
print("patched" if s2 != s else "NOT patched")
open(p, "w", encoding="utf-8").write(s2)
tarfile.open(os.path.join(os.path.dirname(p), "tarzi.tar.gz"), "w:gz").close()
print("empty tarzi.tar.gz created")
