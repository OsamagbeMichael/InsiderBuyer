import { FolderTabs } from "@/components/folder-tabs";
import { Skyline } from "@/components/skyline";
import { everyCluster } from "@/lib/clusters";
import { toWeeks } from "@/lib/weeks";

export const revalidate = 3600; // serve a saved copy, rebuilt at most once an hour

export default async function Page() {
  return (
    <>
      <Skyline weeks={toWeeks(await everyCluster())} />
      <div className="mt-16">
        <FolderTabs />
        <div className="folder h-14" />
      </div>
    </>
  );
}
