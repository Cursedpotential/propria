"""Unknown files are cataloged, never force-classified."""
class UnknownDetector:
    name='unknown'
    version='1.0.0'
    capabilities={'kinds':[],'confidence':'needs_review','auto_rules':False}
    def detect(self,container,reader):
        return [],[{'code':'unclassified_source','container_id':container.id,'count':len(container.members)}]
